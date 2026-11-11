"""Accuracy of the fixed-point acting step against DreamerV3 fp32, with bf16 as the error budget.

Acceptance (the bf16-relative criterion): for every metric below, error(fixed vs fp32) must be
no larger than error(bf16 vs fp32) on the same inputs and the same noise.

Data: walker-walk episodes driven by the fp32 DreamerV3 policy (fullstep.golden.dreamer_ref)
with the xorshift64 noise stream. Each recorded step keeps the observation, the carried state
(deter, stoch, prevact) and the noise words.

Formats: each layer's weight format is chosen from max|W| and from the accumulator range seen
on a separate calibration episode (environment seed + 1000, CALIB_STEPS steps), so the evaluation
data is never used to pick formats.

Tests (all with common random numbers):
  T1 one step, teacher-forced: every implementation starts from the fp32 state of that step.
     deter (h')     max and RMS |error|
     posterior      total-variation distance of each group's distribution (deterministic)
     z sample       fraction of groups whose sample differs (same u)
     actor          tanh(mean), std, action (same eps): max (and RMS) |error| with the actor fed
                    the fp32 sample of z, so a rare z flip (counted above) does not masquerade
                    as numerical error. action_own_z (the actor on its own z) is reported too,
                    not graded: its maximum is set by the few z flips.
  T2 h-recurrent windows of WINDOW steps: each implementation feeds back its own h; z, a_prev and
     obs stay teacher-forced (the closed-loop h test of the GRU work, now with every layer).
     deter max |error| at every step of the window, worst over windows.
  T3 closed loop in the environment (not graded): each implementation drives its own episodes
     (same environment seeds, same noise stream); episode returns. Meaningful only with trained
     parameters (--ckpt); with the provisional parameters it is a smoke test of the whole loop.

Usage: python -m fullstep.eval.accuracy [--ckpt agent.pkl] [--episodes 2] [--steps 500]
Writes fullstep/results/accuracy.{json,md}.
"""
import argparse
import json
import pathlib
import time

import numpy as np

from fullstep.golden import dreamer_ref
from fullstep.golden import fixed as FX
from fullstep.golden import float_ref
from fullstep.golden import model as M
from fullstep.golden import noise as noise_lib
from fullstep.golden import params_io

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'
WINDOW = 15
CALIB_STEPS = 300


def make_env(seed):
  from dm_control import suite
  return suite.load('walker', 'walk', task_kwargs={'random': seed})


def obs_of(ts):
  return {k: np.asarray(ts.observation[k], np.float32) for k in M.OBS_KEYS}


def carry_from(state):
  import jax.numpy as jnp
  return ({}, {'deter': jnp.asarray(state['deter'][None], jnp.float32),
               'stoch': jnp.asarray(state['stoch'][None], jnp.float32)},
          {}, {'action': jnp.asarray(state['prevact'][None], jnp.float32)})


def record(ref32, dims, episodes, steps, seed):
  """Run the fp32 policy in the environment; return a list of per-step records."""
  rng = noise_lib.XorShift64(0x9E3779B97F4A7C15 ^ seed)
  recs, returns = [], []
  for ep in range(episodes):
    env = make_env(seed + ep)
    ts = env.reset()
    state = float_ref.initial_state(dims)
    ret = 0.0
    for t in range(steps):
      obs = obs_of(ts)
      nw = noise_lib.step_noise(rng, dims.stoch, dims.act)
      _, act, out = ref32.step(carry_from(state), obs, t == 0, nw)
      recs.append(dict(obs=obs, is_first=(t == 0), state=state, noise=nw, out=out, act=act))
      state = dict(deter=out['deter'], stoch=out['stoch'], prevact=act)
      ts = env.step(np.clip(act, -1, 1))
      ret += float(ts.reward or 0.0)
    returns.append(ret)
  return recs, returns


def tv(p, q):
  return 0.5 * np.abs(np.asarray(p, np.float64) - np.asarray(q, np.float64)).sum(-1)


def one_step_errors(recs, run):
  """T1. run(rec, force_z) -> dict(deter, probs, z_sampled, mean, std, action) as floats."""
  agg = {k: [] for k in ('deter', 'tv', 'zmis', 'mean', 'std', 'action', 'action_own')}
  for r in recs:
    ref = r['out']
    zref = ref['stoch'].argmax(-1)
    o = run(r, zref)
    own = run(r, None)
    agg['deter'].append(np.abs(o['deter'] - ref['deter']))
    agg['tv'].append(tv(o['probs'], ref['probs']))
    agg['zmis'].append(np.asarray(o['z_sampled']) != zref)
    agg['mean'].append(np.abs(o['mean'] - ref['mean']))
    agg['std'].append(np.abs(o['std'] - ref['std']))
    agg['action'].append(np.abs(o['action'] - r['act']))
    agg['action_own'].append(np.abs(own['action'] - r['act']))
  cat = {k: np.concatenate([np.ravel(v) for v in vs]) for k, vs in agg.items()}
  return {
      'deter_max': float(cat['deter'].max()), 'deter_rms': float(np.sqrt(np.mean(cat['deter'] ** 2))),
      'post_tv_mean': float(cat['tv'].mean()), 'post_tv_max': float(cat['tv'].max()),
      'z_mismatch_rate': float(cat['zmis'].mean()),
      'tanh_mean_max': float(cat['mean'].max()), 'std_max': float(cat['std'].max()),
      'action_max': float(cat['action'].max()),
      'action_rms': float(np.sqrt(np.mean(cat['action'] ** 2))),
      'action_own_z_max': float(cat['action_own'].max()),
  }


def window_errors(recs, run_window):
  """T2. Worst deter error at each step of every WINDOW-step window (windows start every WINDOW)."""
  worst = np.zeros(WINDOW)
  n = 0
  for s in range(0, len(recs) - WINDOW + 1, WINDOW):
    win = recs[s:s + WINDOW]
    hs = run_window(win)
    err = np.array([np.abs(h - r['out']['deter']).max() for h, r in zip(hs, win)])
    worst = np.maximum(worst, err)
    n += 1
  return dict(windows=n, deter_max_per_step=[float(v) for v in worst], deter_max=float(worst.max()))


def closed_loop(step_fn, init_state, dims, episodes, steps, seed):
  """T3. step_fn(state, obs, is_first, noise) -> (state, action float [A]). Returns episode returns."""
  rng = noise_lib.XorShift64(0x9E3779B97F4A7C15 ^ seed)
  returns = []
  for ep in range(episodes):
    env = make_env(seed + ep)
    ts = env.reset()
    state, ret = init_state(), 0.0
    for t in range(steps):
      nw = noise_lib.step_noise(rng, dims.stoch, dims.act)
      state, act = step_fn(state, obs_of(ts), t == 0, nw)
      ts = env.step(np.clip(act, -1, 1))
      ret += float(ts.reward or 0.0)
    returns.append(ret)
  return returns


def main():
  ap = argparse.ArgumentParser()
  ap.add_argument('--ckpt', default='')
  ap.add_argument('--episodes', type=int, default=2)
  ap.add_argument('--steps', type=int, default=500)
  ap.add_argument('--seed', type=int, default=0)
  ap.add_argument('--out', default=str(RESULTS / 'accuracy'))
  args = ap.parse_args()
  t0 = time.time()
  if args.ckpt:
    params, prov = params_io.load_checkpoint(args.ckpt)
  else:
    params, prov = params_io.provisional(args.seed)
  ref32 = dreamer_ref.DreamerRef('float32')
  ref32.load_params(params)
  dims = M.make_dims(params, ref32.stoch)
  recs, returns = record(ref32, dims, args.episodes, args.steps, args.seed)
  cal_recs, _ = record(ref32, dims, 1, CALIB_STEPS, args.seed + 1000)
  calib = FX.calibrate(params, dims, ((r['state'], r['obs'], r['is_first'], r['noise']) for r in cal_recs))

  qp = FX.quantize_params(params, calib)
  stats = FX.Stats()

  def run_fixed(r, h=None, force_z=None):
    st = FX.quantize_state(r['state'], dims)
    if h is not None:
      st['h'] = h
    _, _, it = FX.step_fx(qp, dims, st, FX.quantize_obs(r['obs']), r['is_first'], r['noise'], stats,
                          force_z=force_z)
    d = FX.dequantize_internals(it)
    return d, it['h']

  ref16 = dreamer_ref.DreamerRef('bfloat16')
  ref16.load_params(params)

  def run_bf16(r, force_z=None, deter=None):
    state = dict(r['state'])
    if deter is not None:
      state['deter'] = deter
    _, act, out = ref16.step(carry_from(state), r['obs'], r['is_first'], r['noise'], force_z=force_z)
    return dict(out, action=act)

  def run_np32(r, force_z=None):
    _, act, it = float_ref.step(params, dims, r['state'], r['obs'], r['is_first'], r['noise'])
    return dict(it, z_sampled=it['z'], action=act)

  t1 = {
      'fixed': one_step_errors(recs, lambda r, fz: run_fixed(r, force_z=fz)[0]),
      'bf16': one_step_errors(recs, run_bf16),
      'numpy_fp32': one_step_errors(recs, run_np32),
  }

  def win_fixed(win):
    h, hs = None, []
    for r in win:
      d, h = run_fixed(r, h)
      hs.append(d['deter'])
    return hs

  def win_bf16(win):
    deter, hs = None, []
    for r in win:
      o = run_bf16(r, deter=deter)
      deter = o['deter']
      hs.append(deter)
    return hs

  t2 = {'fixed': window_errors(recs, win_fixed), 'bf16': window_errors(recs, win_bf16)}

  def cl_fixed(state, obs, first, nw):
    state, act, _ = FX.step_fx(qp, dims, state, FX.quantize_obs(obs), first, nw)
    return state, act / 2.0 ** FX.X_FRAC

  def cl_bf16(carry, obs, first, nw):
    carry, act, _ = ref16.step(carry, obs, first, nw)
    return carry, act

  t3 = {'fp32': returns,
        'bf16': closed_loop(cl_bf16, ref16.initial, dims, args.episodes, args.steps, args.seed),
        'fixed': closed_loop(cl_fixed, lambda: FX.initial_state(dims), dims, args.episodes, args.steps,
                             args.seed)}

  verdict = {}
  for k in t1['fixed']:
    if k != 'action_own_z_max':
      verdict['T1 ' + k] = t1['fixed'][k] <= t1['bf16'][k]
  verdict['T2 deter_max (every step)'] = all(
      a <= b for a, b in zip(t2['fixed']['deter_max_per_step'], t2['bf16']['deter_max_per_step']))
  ranges = {k: v for k, v in sorted(stats.d.items())}
  res = dict(params=prov, episodes=args.episodes, steps_per_episode=args.steps, seed=args.seed,
             recorded_steps=len(recs), fp32_episode_returns=returns, window=WINDOW,
             T1=t1, T2=t2, T3_returns=t3, pass_=verdict, all_pass=all(verdict.values()),
             formats={k: dict(wf=q.wf, bs=q.bs, sf=q.sf, calib_acc_max=calib.get(k)) for k, q in qp.items()},
             ranges=ranges, wall_s=round(time.time() - t0, 1))
  out = pathlib.Path(args.out)
  out.parent.mkdir(parents=True, exist_ok=True)
  out.with_suffix('.json').write_text(json.dumps(res, indent=1))
  out.with_suffix('.md').write_text(to_md(res))
  print(to_md(res))


def fmt(v):
  return f'{v:.3g}' if isinstance(v, float) else str(v)


def to_md(r):
  L = ['# Full acting step: fixed point vs fp32 (bf16 as the budget)', '',
       '<!-- Written by fullstep/eval/accuracy.py. Do not edit. -->', '',
       f'Parameters: {r["params"]}.', '',
       f'Data: {r["episodes"]} walker-walk episodes x {r["steps_per_episode"]} steps driven by the '
       f'fp32 policy ({r["recorded_steps"]} steps; fp32 episode returns '
       f'{", ".join(f"{x:.1f}" for x in r["fp32_episode_returns"])}). Same noise words for every '
       f'implementation.', '',
       '## T1: one step, teacher-forced', '',
       '| metric | fixed | bf16 (budget) | fixed <= bf16 | numpy fp32 (sanity) |', '|---|---|---|---|---|']
  for k in r['T1']['fixed']:
    ok = r['pass_'].get('T1 ' + k)
    mark = '(not graded)' if ok is None else ('yes' if ok else '**no**')
    L.append(f'| {k} | {fmt(r["T1"]["fixed"][k])} | {fmt(r["T1"]["bf16"][k])} | '
             f'{mark} | {fmt(r["T1"]["numpy_fp32"][k])} |')
  L += ['', 'Actor rows (tanh_mean, std, action) feed the actor the fp32 sample of z; z flips are '
        'counted by z_mismatch_rate. action_own_z_max uses each implementation\'s own z.']
  L += ['', f'## T2: {r["window"]}-step windows, own h fed back ({r["T2"]["fixed"]["windows"]} windows)', '',
        '| step | ' + ' | '.join(str(i + 1) for i in range(r['window'])) + ' |',
        '|---|' + '---|' * r['window']]
  for impl in ('fixed', 'bf16'):
    L.append(f'| {impl} | ' + ' | '.join(f'{v:.2g}' for v in r['T2'][impl]['deter_max_per_step']) + ' |')
  L += ['', f'T2 fixed <= bf16 at every step: {"yes" if r["pass_"]["T2 deter_max (every step)"] else "**no**"}.',
        '', '## T3: closed loop in the environment (not graded)', '',
        '| implementation | episode returns |', '|---|---|']
  for impl, rets in r['T3_returns'].items():
    L.append(f'| {impl} | {", ".join(f"{x:.1f}" for x in rets)} |')
  L += ['', f'**Overall (T1 + T2): {"PASS" if r["all_pass"] else "FAIL"}**', '',
        '## Formats chosen per layer (fractional bits)', '',
        f'From max|W| and the calibration episode ({CALIB_STEPS} steps, environment seed + 1000).', '',
        '| layer | wf (W) | bs (bias shift) | sf (norm scale) | calibrated max abs Linear output |',
        '|---|---|---|---|---|']
  for k, v in r['formats'].items():
    L.append(f'| {k} | {v["wf"]} | {v["bs"]} | {v["sf"] or "-"} | {v["calib_acc_max"]:.3g} |')
  acc = {k[:-len('/acc_max')]: v for k, v in r['ranges'].items() if k.endswith('/acc_max')}
  ovf = [k[:-len('/overflow')] for k, v in r['ranges'].items() if k.endswith('/overflow') and v]
  sat = {k[:-len('/norm_y_sat')]: v for k, v in r['ranges'].items() if k.endswith('/norm_y_sat') and v}
  L += ['', f'Accumulator overflow on the evaluation data: {", ".join(ovf) if ovf else "none"}. '
        f'RMSNorm outputs saturated at Q4.11: {sat if sat else "none"}.',
        f'Largest accumulator, as a fraction of int32: '
        f'{max(v / 2 ** 31 for v in acc.values()):.3f} ({max(acc, key=acc.get)}).']
  L += ['', f'Wall time {r["wall_s"]} s.', '']
  return '\n'.join(L)


if __name__ == '__main__':
  main()
