"""Teacher-forced check of the golden models against a DreamerV3 fp32 reference trace (trained weights).

Inputs, from the Great Lakes export bundle:
  --params   params.npz (export: every checkpoint tensor under its DreamerV3 name + metadata)
  --trace    the fp32 reference trace (.npz), one row per acting step of a closed-loop rollout
  --summary  the replay's summary.json (strict / jit bf16 errors on the same trace), optional

Every row t is replayed on its own (teacher forcing): the carry going in (h_prev, z_prev, a_prev),
obs_t, is_first_t and DreamerV3's own noise (Gumbel g [S, C], eps [A]) go into
  float_ref.step  float32 NumPy port: on trained weights it must match the trace to ~1e-6
  fixed.step_fx   bit-exact fixed point, formats calibrated on the --calib-episodes rows
and each output is compared with the trace with the replay's metrics: p99 / p99.9 / max absolute
error per tensor (actor outputs on rows where all z groups match), z mismatch fraction per group.
Pass rule (fullstep/docs, Step 3): fixed p99.9 <= strict-bf16 p99.9 for every tensor and fixed z
mismatch <= strict-bf16 z mismatch; max and jit-bf16 are reported for information.

TRACE_KEYS maps our names to the trace's keys; adjust it (or pass --keys JSON) to SCHEMA.md.

Usage (repo root):
  python -m fullstep.eval.trace_check --params P --trace T [--summary S] [--out fullstep/results/trace_check]
  python -m fullstep.eval.trace_check --selftest      # synthetic weights and trace, no files needed
"""
import argparse
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
  sys.path.insert(0, str(REPO))

from fullstep.golden import fixed as FX  # noqa: E402
from fullstep.golden import float_ref  # noqa: E402
from fullstep.golden import model as M  # noqa: E402
from fullstep.golden import params_io  # noqa: E402

STOCH = 32
OBS_SIZES = {'height': 1, 'orientations': 14, 'velocity': 9}   # DictConcat order
TRACE_KEYS = dict(obs='obs', is_first='is_first', episode='episode', h_prev='h_prev', z_prev='z_prev',
                  a_prev='a_prev', gumbel='gumbel', eps='eps', tokens='tokens', h='h',
                  post_logit='post_logit', post_probs='post_probs', z='z', act_mean='act_mean',
                  act_std='act_std', action='action')
STATE_TENSORS = ('tokens', 'h', 'post_logit', 'post_probs')
ACTOR_TENSORS = ('act_mean', 'act_std', 'action', 'action_env')
STATS = ('p99', 'p99.9', 'max', 'mean')


# ------------------------------------------------------------------ trace I/O

def _zidx(v, S):
  """z as class indices [N, S] from indices or one-hot [N, S, C] / [N, S * C]."""
  v = np.asarray(v)
  if v.ndim == 2 and v.shape[1] == S and np.issubdtype(v.dtype, np.integer):
    return v.astype(np.int64)
  return v.reshape(v.shape[0], S, -1).argmax(-1)


def load_trace(path, keys=TRACE_KEYS, S=STOCH):
  with np.load(path, allow_pickle=False) as f:
    d = {k: f[k] for k in f.files}
  g = lambda name: d[keys[name]]
  N = len(g('is_first'))
  if keys['obs'] in d:
    obs = np.asarray(g('obs'), np.float32).reshape(N, -1)
  else:  # one key per observation entry, e.g. 'obs/height'
    obs = np.concatenate([np.asarray(d[f'{keys["obs"]}/{k}'], np.float32).reshape(N, -1) for k in OBS_SIZES], -1)
  is_first = np.asarray(g('is_first')).astype(bool).reshape(N)
  episode = (np.asarray(d[keys['episode']]).reshape(N) if keys['episode'] in d
             else np.cumsum(is_first) - 1)
  t = dict(obs=obs, is_first=is_first, episode=episode.astype(np.int64),
           h_prev=np.asarray(g('h_prev'), np.float32).reshape(N, -1),
           z_prev=_zidx(g('z_prev'), S), a_prev=np.asarray(g('a_prev'), np.float32).reshape(N, -1),
           gumbel=np.asarray(g('gumbel'), np.float64).reshape(N, S, -1),
           eps=np.asarray(g('eps'), np.float64).reshape(N, -1),
           tokens=np.asarray(g('tokens'), np.float64).reshape(N, -1),
           h=np.asarray(g('h'), np.float64).reshape(N, -1),
           post_logit=np.asarray(g('post_logit'), np.float64).reshape(N, S, -1),
           post_probs=np.asarray(g('post_probs'), np.float64).reshape(N, S, -1),
           z=_zidx(g('z'), S), act_mean=np.asarray(g('act_mean'), np.float64).reshape(N, -1),
           act_std=np.asarray(g('act_std'), np.float64).reshape(N, -1),
           action=np.asarray(g('action'), np.float64).reshape(N, -1))
  return t


def obs_dict(row):
  out, i = {}, 0
  for k, n in OBS_SIZES.items():
    out[k] = row[i:i + n]
    i += n
  return out


def _state(t, i, dims):
  return dict(deter=t['h_prev'][i], stoch=np.eye(dims.classes, dtype=np.float32)[t['z_prev'][i]],
              prevact=t['a_prev'][i])


def _noise(t, i):
  return dict(gumbel=t['gumbel'][i], eps=t['eps'][i])


# ------------------------------------------------------------------ replay

def calibration(params, dims, t, rows):
  return FX.calibrate(params, dims, ((_state(t, i, dims), obs_dict(t['obs'][i]), bool(t['is_first'][i]),
                                       _noise(t, i)) for i in rows))


def replay(params, dims, qp, t):
  """Teacher-forced float_ref and fixed outputs for every row."""
  N = len(t['is_first'])
  keys = ('tokens', 'h', 'post_logit', 'post_probs', 'z', 'act_mean', 'act_std', 'action')
  fl = {k: [] for k in keys}
  fx = {k: [] for k in keys}
  for i in range(N):
    st, obs, first, nw = _state(t, i, dims), obs_dict(t['obs'][i]), bool(t['is_first'][i]), _noise(t, i)
    _, act, it = float_ref.step(params, dims, st, obs, first, nw)
    for k, v in (('tokens', it['tokens']), ('h', it['deter']), ('post_logit', it['logits']),
                 ('post_probs', it['probs']), ('z', it['z']), ('act_mean', it['mean']),
                 ('act_std', it['std']), ('action', act)):
      fl[k].append(np.asarray(v, np.float64))
    _, _, itq = FX.step_fx(qp, dims, FX.quantize_state(st, dims), FX.quantize_obs(obs), first, nw)
    d = FX.dequantize_internals(itq)
    for k, v in (('tokens', d['tokens']), ('h', d['deter']), ('post_logit', d['logits']),
                 ('post_probs', d['probs']), ('z', itq['z_sampled']), ('act_mean', d['mean']),
                 ('act_std', d['std']), ('action', d['action'])):
      fx[k].append(np.asarray(v, np.float64))
  return {k: np.stack(v) for k, v in fl.items()}, {k: np.stack(v) for k, v in fx.items()}


def _stats(err):
  err = np.abs(np.asarray(err, np.float64)).reshape(-1)
  if not err.size:
    return {s: None for s in STATS}
  return {'p99': float(np.quantile(err, 0.99)), 'p99.9': float(np.quantile(err, 0.999)),
          'max': float(err.max()), 'mean': float(err.mean())}


def metrics(out, t):
  """The replay's metrics for one model's outputs against the trace."""
  zm = out['z'] == t['z']                        # [N, S]
  rows = zm.all(-1)
  m = {'rows': int(len(rows)), 'z_matched_rows': int(rows.sum()),
       'z_mismatch': float(1 - zm.mean()), 'rows_with_z_flip': float(1 - rows.mean())}
  for k in STATE_TENSORS:
    m[k] = _stats(out[k] - t[k])
  ref = dict(act_mean=t['act_mean'], act_std=t['act_std'], action=t['action'],
             action_env=np.clip(t['action'], -1, 1))
  got = dict(act_mean=out['act_mean'], act_std=out['act_std'], action=out['action'],
             action_env=np.clip(out['action'], -1, 1))
  for k in ACTOR_TENSORS:
    m[k] = _stats((got[k] - ref[k])[rows])
  return m


# ------------------------------------------------------------------ thresholds and report

def load_thresholds(path):
  """summary.json -> {'strict': {tensor: {stat: v}, 'z_mismatch': v}, 'jit': {...}}.

  Accepts that layout directly; otherwise looks one level down for 'strict' / 'jit' entries."""
  s = json.loads(pathlib.Path(path).read_text())
  if 'strict' not in s:
    for v in s.values():
      if isinstance(v, dict) and 'strict' in v:
        s = v
        break
  if 'strict' not in s:
    raise KeyError(f'{path}: no strict/jit thresholds found; top-level keys: {sorted(s)}')
  return {k: s[k] for k in ('strict', 'jit') if k in s}


def judge(fx, thr):
  if not thr or 'strict' not in thr:
    return None
  st = thr['strict']
  verdict = {}
  for k in STATE_TENSORS + ACTOR_TENSORS:
    if k in st and fx[k]['p99.9'] is not None:
      verdict[k] = fx[k]['p99.9'] <= st[k]['p99.9']
  if 'z_mismatch' in st:
    verdict['z_mismatch'] = fx['z_mismatch'] <= st['z_mismatch']
  verdict['all'] = all(verdict.values())
  return verdict


def _f(v):
  return '–' if v is None else f'{v:.3g}'


def report(info, fl, fx, thr, verdict, formats):
  L = ['# Golden model vs DreamerV3 fp32 trace (teacher-forced)', '',
       f'Machine-written by `fullstep/eval/trace_check.py`. Parameters: {info["params"]}. '
       f'Trace: {info["trace"]} ({fx["rows"]} rows). Formats calibrated on episodes {info["calib"]} '
       f'({info["calib_rows"]} rows). Pass rule: fixed p99.9 ≤ strict-bf16 p99.9 per tensor and fixed z '
       'mismatch ≤ strict-bf16; actor outputs on rows where every z group matches the trace.', '',
       '## Fixed point vs the fp32 trace', '',
       '| tensor | fixed p99 | fixed p99.9 | fixed max | strict p99.9 | jit p99.9 | pass |',
       '| --- | --- | --- | --- | --- | --- | --- |']
  strict = (thr or {}).get('strict', {})
  jit = (thr or {}).get('jit', {})
  for k in STATE_TENSORS + ACTOR_TENSORS:
    ok = '' if not verdict or k not in verdict else ('yes' if verdict[k] else '**no**')
    L.append(f'| {k} | {_f(fx[k]["p99"])} | {_f(fx[k]["p99.9"])} | {_f(fx[k]["max"])} | '
             f'{_f(strict.get(k, {}).get("p99.9"))} | {_f(jit.get(k, {}).get("p99.9"))} | {ok} |')
  zok = '' if not verdict or 'z_mismatch' not in verdict else ('yes' if verdict['z_mismatch'] else '**no**')
  L += [f'| z mismatch (per group) | | {fx["z_mismatch"]:.3%} | | {_f(strict.get("z_mismatch"))} | '
        f'{_f(jit.get("z_mismatch"))} | {zok} |', '',
        f'Rows with a z flip: {fx["rows_with_z_flip"]:.1%} ({fx["rows"] - fx["z_matched_rows"]} of {fx["rows"]}).',
        '', f'Overall: {"PASS" if verdict and verdict["all"] else ("FAIL" if verdict else "no thresholds given")}', '',
        '## float32 NumPy port vs the trace (must be at the fp32 noise floor, ~1e-6)', '',
        '| tensor | max | mean |', '| --- | --- | --- |']
  for k in STATE_TENSORS + ACTOR_TENSORS:
    L.append(f'| {k} | {_f(fl[k]["max"])} | {_f(fl[k]["mean"])} |')
  L += [f'| z mismatch (per group) | {fl["z_mismatch"]:.3%} | |', '',
        '## Formats (weight fractional bits wf, bias shift bs)', '', '| layer | wf | bs | sf |',
        '| --- | --- | --- | --- |']
  for name, q in formats.items():
    L.append(f'| {name} | {q.wf} | {q.bs} | {q.sf if q.s is not None else "–"} |')
  return '\n'.join(L) + '\n'


def check(params, meta_desc, t, calib_episodes, thr=None, trace_desc=''):
  dims = M.make_dims(params, STOCH)
  calib_rows = np.nonzero(np.isin(t['episode'], calib_episodes))[0]
  qp = FX.quantize_params(params, calibration(params, dims, t, calib_rows))
  fl_out, fx_out = replay(params, dims, qp, t)
  fl, fx = metrics(fl_out, t), metrics(fx_out, t)
  verdict = judge(fx, thr)
  info = dict(params=meta_desc, trace=trace_desc, calib=list(map(int, calib_episodes)),
              calib_rows=int(len(calib_rows)))
  md = report(info, fl, fx, thr, verdict, qp)
  js = dict(info=info, float_port=fl, fixed=fx, thresholds=thr, verdict=verdict,
            formats={k: dict(wf=q.wf, bs=q.bs, sf=q.sf) for k, q in qp.items()})
  return md, js


# ------------------------------------------------------------------ synthetic self-test

def synthetic_trace(params, episodes=2, steps=40, seed=0):
  """Closed-loop float_ref rollout in TRACE_KEYS layout (random observations): plumbing test only."""
  dims = M.make_dims(params, STOCH)
  rng = np.random.default_rng(seed)
  rows = {k: [] for k in TRACE_KEYS}
  for ep in range(episodes):
    st = float_ref.initial_state(dims)
    for t in range(steps):
      obs = rng.normal(size=sum(OBS_SIZES.values())).astype(np.float32) * 2
      nw = dict(gumbel=rng.gumbel(size=(dims.stoch, dims.classes)), eps=rng.normal(size=dims.act))
      st2, act, it = float_ref.step(params, dims, st, obs_dict(obs), t == 0, nw)
      for k, v in (('obs', obs), ('is_first', t == 0), ('episode', ep), ('h_prev', st['deter']),
                   ('z_prev', st['stoch']), ('a_prev', st['prevact']), ('gumbel', nw['gumbel']),
                   ('eps', nw['eps']), ('tokens', it['tokens']), ('h', it['deter']),
                   ('post_logit', it['logits']), ('post_probs', it['probs']), ('z', it['z']),
                   ('act_mean', it['mean']), ('act_std', it['std']), ('action', act)):
        rows[k].append(np.asarray(v))
      st = st2
  return {k: np.stack(v) for k, v in rows.items()}


def main(argv=None):
  ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  ap.add_argument('--params')
  ap.add_argument('--trace')
  ap.add_argument('--summary')
  ap.add_argument('--keys', help='JSON object overriding TRACE_KEYS entries')
  ap.add_argument('--calib-episodes', default='0', help='comma-separated episode indices')
  ap.add_argument('--out', default=str(REPO / 'fullstep' / 'results' / 'trace_check'))
  ap.add_argument('--selftest', action='store_true')
  a = ap.parse_args(argv)
  calib = [int(x) for x in a.calib_episodes.split(',')]
  if a.selftest:
    params = params_io.synthetic(0)
    tr = synthetic_trace(params)
    tmp = pathlib.Path(a.out).with_suffix('.selftest.npz')
    np.savez(tmp, **tr)
    t = load_trace(tmp)
    tmp.unlink()
    md, js = check(params, 'synthetic size1m (params_io.synthetic(0))', t, calib, None, 'synthetic closed loop')
    print(md)
    return js
  if not (a.params and a.trace):
    ap.error('--params and --trace are required (or --selftest)')
  keys = dict(TRACE_KEYS, **(json.loads(a.keys) if a.keys else {}))
  params, meta = params_io.load_export(a.params)
  t = load_trace(a.trace, keys)
  thr = load_thresholds(a.summary) if a.summary else None
  md, js = check(params, params_io.describe(meta, pathlib.Path(a.params).name), t, calib, thr,
                 pathlib.Path(a.trace).name)
  out = pathlib.Path(a.out)
  out.parent.mkdir(parents=True, exist_ok=True)
  out.with_suffix('.md').write_text(md)
  out.with_suffix('.json').write_text(json.dumps(js, indent=1, default=float) + '\n')
  print(md)
  print(f'wrote {out.with_suffix(".md")} and .json')
  return js


if __name__ == '__main__':
  main()
