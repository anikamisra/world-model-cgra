"""DreamerV3 vs TD-MPC2 on walker-walk: kernel-level and rollout-level workload, from the two weight bundles.

Inputs (git-ignored bundles, see multiwm/README.md):
  --dreamer  DreamerV3 export bundle dir (params.npz with every checkpoint tensor; fullstep Step 3)
  --tdmpc2   TD-MPC2 reference bundle dir (params.npz + workload.json; multiwm Step 1)
Writes multiwm/results/workload_compare.{md,json}.

Everything is counted from the parameter shapes and the documented call structure; nothing is estimated from
timings. MAC = one multiply-accumulate inside a Linear layer. "Serial Linear stages" = Linear layers on the
longest chain of data dependencies within one action (each stage waits for the previous one's output).
Bytes assume 16-bit weights (the fixed-point format of fullstep.golden.fixed), fp32 numbers are given where noted.
"""
import argparse
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
  sys.path.insert(0, str(REPO))

from fullstep.golden import model as DM  # noqa: E402
from fullstep.golden import params_io  # noqa: E402

# Real time on DMC walker (25 ms control step): DreamerV3 dmc uses repeat 1 (1,000 actions per episode),
# TD-MPC2's DMC wrapper repeats each action twice (500 actions per episode).
ACTIONS_PER_S = {'DreamerV3': 40, 'TD-MPC2': 20}
W_BYTES = 2             # 16-bit weights
OUT = REPO / 'multiwm' / 'results' / 'workload_compare'


# ------------------------------------------------------------------ DreamerV3

DV3_PRIOR = ('dyn/prior0', 'dyn/prior1', 'dyn/priorlogit')


def dreamer(bundle):
  acting, meta = params_io.load_export(bundle / 'params.npz')
  with np.load(bundle / 'params.npz') as f:
    prior = {k: f[k] for k in f.files if k.startswith('dyn/prior')}
  macs = {l.name: int(np.prod(acting[l.name + '/kernel'].shape)) for l in DM.LAYERS}
  prior_macs = {n: int(np.prod(prior[n + '/kernel'].shape)) for n in DV3_PRIOR}
  stage = lambda names: sum(macs[n] for n in names)
  enc = [f'enc/mlp{i}' for i in range(3)]
  core = ['dyn/dynin0', 'dyn/dynin1', 'dyn/dynin2', 'dyn/dynhid0', 'dyn/dyngru']
  post = ['dyn/obs0', 'dyn/obslogit']
  actor = [f'pol/mlp/linear{i}' for i in range(3)] + ['pol/head/action/mean', 'pol/head/action/stddev']
  acting_macs = sum(macs.values())
  imag_step = stage(core) + sum(prior_macs.values()) + stage(actor)
  norm_rows = [acting[l.norm + '/scale'].size for l in DM.LAYERS if l.norm]
  n_acting = sum(v.size for v in acting.values())
  n_prior = sum(v.size for v in prior.values())
  D, S, C, A = 512, 32, 4, 6
  return dict(
      meta={k: str(v) for k, v in meta.items()},
      macs_per_layer=macs, prior_macs_per_layer=prior_macs,
      stages={'S1 encoder': stage(enc), 'S2-S3 core (dynin, dynhid0, dyngru)': stage(core),
              'S4 posterior': stage(post), 'S5 actor': stage(actor)},
      acting_macs=acting_macs, imagination_step_macs=imag_step,
      params_acting=n_acting, params_prior=n_prior,
      nonlinear={'RMSNorm rows': len(norm_rows), 'RMSNorm elements': int(sum(norm_rows)),
                 'SiLU elements': int(sum(norm_rows)), 'GRU sigmoid (r, u)': 2 * D, 'GRU tanh (c)': D,
                 'unimix softmax exp': S * C, 'categorical samples': S, 'symlog (log1p)': 24,
                 'action tanh + sigmoid': 2 * A, 'Gaussian draws': A},
      # dependency chain: max(encoder 3, core: dynin -> dynhid0 -> dyngru = 3) -> obs0 -> obslogit -> sample
      # -> actor 3 Linear -> heads (mean | stddev in parallel)
      serial_linear_stages=max(3, 3) + 2 + 3 + 1,
      state_between_actions={'h': D, 'z (one-hot)': S * C, 'a_prev': A},
      batch_per_linear=1,
  )


# ------------------------------------------------------------------ TD-MPC2

def tdmpc2(bundle):
  with np.load(bundle / 'params.npz') as f:
    shapes = {k: f[k].shape for k in f.files if f[k].dtype.kind == 'f' and f[k].ndim > 0}
    meta = {k: str(f[k]) for k in ('checkpoint_sha256', 'tdmpc2_commit', 'task', 'model_size') if k in f.files}
  wl = json.loads((bundle / 'workload.json').read_text())
  mac = lambda prefix, n: sum(int(np.prod(shapes[f'{prefix}.{i}.weight'])) for i in range(n))
  per = {'encoder': mac('_encoder.state', 2), 'dynamics': mac('_dynamics', 3), 'reward': mac('_reward', 3),
         'pi': mac('_pi', 3), 'q_ensemble (5 heads)': mac('_Qs.params', 3)}
  H, N, P, I, E = 3, 512, 24, 6, 64
  calls = {'encoder': (1, 1), 'pi': (3 * P + I * N, None), 'dynamics': (2 * P + I * H * N, None),
           'reward': (I * H * N, None), 'q_ensemble (5 heads)': (I * N, None)}
  by_comp = {k: per[k] * n for k, (n, _) in calls.items()}
  total = sum(by_comp.values())
  assert total == wl['analytic']['total_macs'], (total, wl['analytic']['total_macs'])
  assert (total - per['encoder'] - 3 * P * per['pi'] - 2 * P * per['dynamics']) // I == wl['analytic']['macs_per_iteration']
  n_params = sum(int(np.prod(s)) for s in shapes.values())
  return dict(
      meta=meta, macs_per_sample=per, sample_calls={k: n for k, (n, _) in calls.items()},
      macs_by_component=by_comp, acting_macs=total, macs_per_iteration=wl['analytic']['macs_per_iteration'],
      params_acting=n_params,
      planner=dict(horizon=H, samples=N, policy_trajectories=P, iterations=I, elites=E),
      nonlinear=wl['analytic']['vector_ops'], transcendentals=wl['analytic']['transcendentals'],
      # encoder 2 -> policy trajectories (pi 3, next 3, pi 3, next 3, pi 3 = 15) -> 6 x [3 x next (3) + pi (3)
      # + Q (3)] (reward runs beside next and joins only at the value; top-k / MPPI update between iterations)
      serial_linear_stages=2 + 15 + I * (H * 3 + 3 + 3),
      state_between_actions={'prev_mean (H x A)': H * 6},
      state_per_iteration={'z (N x 512)': N * 512, 'actions (H x N x A)': H * N * 6, 'G, value': 2 * N,
                           'elites, scores': 3 * E, 'mean, std': 2 * H * 6},
      batch_per_linear=N,
      savings=wl['analytic']['observations'],
  )


# ------------------------------------------------------------------ comparison

def compare(dv, td):
  out = {}
  for name, m in (('DreamerV3', dv), ('TD-MPC2', td)):
    macs, params = m['acting_macs'], m['params_acting']
    out[name] = dict(
        macs_per_action=macs, params=params, weight_bytes=params * W_BYTES,
        macs_per_weight_per_action=macs / params,
        serial_linear_stages=m['serial_linear_stages'],
        avg_macs_per_serial_stage=macs / m['serial_linear_stages'],
        batch_per_linear=m['batch_per_linear'],
        actions_per_s=ACTIONS_PER_S[name],
        gmac_per_s_realtime=macs * ACTIONS_PER_S[name] / 1e9,
        state_between_actions_values=int(sum(m['state_between_actions'].values())),
    )
  out['ratio_macs'] = td['acting_macs'] / dv['acting_macs']
  out['dreamer_imagination_step_macs'] = dv['imagination_step_macs']
  return out


def fmt(n):
  return f'{n:,.0f}' if isinstance(n, (int, np.integer)) or float(n).is_integer() else f'{n:,.3g}'


def report(dv, td, cmp):
  L = ['# DreamerV3 vs TD-MPC2 on walker-walk: workload from the weight bundles', '',
       'Machine-written by `multiwm/eval/workload_compare.py` from the two bundles (DreamerV3: our run, '
       f'agent.pkl {dv["meta"].get("checkpoint_sha256", "?")[:8]}…, env step {dv["meta"].get("checkpoint_step", "?")}; '
       f'TD-MPC2: official walker-walk-1.pt {td["meta"].get("checkpoint_sha256", "?")[:8]}…, model_size 5). '
       'MAC = multiply-accumulate in a Linear layer. Weights counted at 16 bit. Real time on DMC walker (25 ms '
       'control step): DreamerV3 acts every control step (repeat 1, 40 actions/s), TD-MPC2 every second one '
       '(repeat 2, 20 actions/s).', '',
       '## Per action', '', '| | DreamerV3 (acting step) | TD-MPC2 (MPPI planning) |', '| --- | --- | --- |']
  d, t = cmp['DreamerV3'], cmp['TD-MPC2']
  rows = [('MACs per action', d['macs_per_action'], t['macs_per_action']),
          ('acting parameters', d['params'], t['params']),
          ('weight bytes (16 bit)', d['weight_bytes'], t['weight_bytes']),
          ('MACs per weight per action (reuse)', d['macs_per_weight_per_action'], t['macs_per_weight_per_action']),
          ('batch of each Linear call', d['batch_per_linear'], t['batch_per_linear']),
          ('serial Linear stages per action', d['serial_linear_stages'], t['serial_linear_stages']),
          ('average MACs per serial stage', d['avg_macs_per_serial_stage'], t['avg_macs_per_serial_stage']),
          ('actions per second in real time', d['actions_per_s'], t['actions_per_s']),
          ('GMAC/s needed for real time', d['gmac_per_s_realtime'], t['gmac_per_s_realtime']),
          ('state kept between actions (values)', d['state_between_actions_values'],
           t['state_between_actions_values'])]
  for name, a, b in rows:
    L.append(f'| {name} | {fmt(a)} | {fmt(b)} |')
  L += ['', f'TD-MPC2 does {cmp["ratio_macs"]:,.0f}x the MACs of DreamerV3 per action.', '',
        '## DreamerV3 by stage (acting step)', '', '| stage | MACs |', '| --- | --- |']
  for k, v in dv['stages'].items():
    L.append(f'| {k} | {fmt(v)} |')
  L += [f'| **total** | **{fmt(dv["acting_macs"])}** |', '',
        f'One imagination step (core + prior + actor, the training-time rollout): '
        f'{fmt(dv["imagination_step_macs"])} MACs per trajectory.', '',
        '## TD-MPC2 by network (planning)', '', '| network | MACs per sample | sample calls per action | MACs per action |',
        '| --- | --- | --- | --- |']
  for k in td['macs_per_sample']:
    L.append(f'| {k} | {fmt(td["macs_per_sample"][k])} | {fmt(td["sample_calls"][k])} | '
             f'{fmt(td["macs_by_component"][k])} |')
  L += [f'| **total** | | | **{fmt(td["acting_macs"])}** |', '',
        '## Non-MAC work per action', '', '| DreamerV3 | count |', '| --- | --- |']
  for k, v in dv['nonlinear'].items():
    L.append(f'| {k} | {fmt(v)} |')
  L += ['', '| TD-MPC2 | count |', '| --- | --- |']
  for k, v in td['nonlinear'].items():
    if isinstance(v, (int, float)):
      L.append(f'| {k} | {fmt(v)} |')
  return '\n'.join(L) + '\n'


def main(argv=None):
  ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  ap.add_argument('--dreamer', required=True)
  ap.add_argument('--tdmpc2', required=True)
  ap.add_argument('--out', default=str(OUT))
  a = ap.parse_args(argv)
  dv, td = dreamer(pathlib.Path(a.dreamer)), tdmpc2(pathlib.Path(a.tdmpc2))
  cmp = compare(dv, td)
  md = report(dv, td, cmp)
  out = pathlib.Path(a.out)
  out.parent.mkdir(parents=True, exist_ok=True)
  out.with_suffix('.md').write_text(md)
  out.with_suffix('.json').write_text(json.dumps(dict(dreamerv3=dv, tdmpc2=td, compare=cmp), indent=1,
                                                 default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
  print(md)
  return cmp


if __name__ == '__main__':
  main()
