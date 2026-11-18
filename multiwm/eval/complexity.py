"""Computational complexity of the three multiwm workloads, as closed-form counts in the model dimensions.

Workloads (forward only):
  dv3_acting       DreamerV3 Agent.policy: encoder, RSSM observe step (core + posterior), actor; batch 1
  dv3_imagination  DreamerV3 imagination as in training: B = 1,024 start states x H = 15 steps of
                   core + prior + actor; optionally the reward / continue / critic heads on every imagined
                   state (forward only; what the returns of the rollout are computed from)
  tdmpc2_planning  TD-MPC2 MPPI planning per action: N = 512 samples x H = 3 steps x I = 6 iterations

The formulas are checked against the exact counts from the weight bundles for the configurations we run
(DreamerV3 size1m: 375,424 MACs and 379,404 acting parameters; TD-MPC2 5M: 23,213,053,952 MACs and 4,960,618
acting parameters) and then evaluated for other model sizes. MAC = multiply-accumulate in a Linear layer.

Usage: python -m multiwm.eval.complexity [--out multiwm/results/complexity]
"""
import argparse
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
OUT = REPO / 'multiwm' / 'results' / 'complexity'
OBS, ACT = 24, 6               # walker-walk, proprioceptive


# ------------------------------------------------------------------ DreamerV3 (e01491f configs.yaml)

DV3_SIZES = {  # preset: (deter D, hidden Hd, classes C, units U); stoch S = 32, blocks G = 8 in all presets
    'size1m': (512, 64, 4, 64), 'size12m': (2048, 256, 16, 256), 'size25m': (3072, 384, 24, 384),
    'size50m': (4096, 512, 32, 512)}
DV3_S, DV3_G, BINS = 32, 8, 255
DV3_IMAG = dict(B=1024, H=15)   # 16 x 64 replayed states, imag_length 15


def dv3_layers(D, Hd, C, U, S=DV3_S, G=DV3_G):
  """(name, in, out, groups, has_norm) for every Linear; BlockLinear: in/out are per group."""
  Z = S * C
  enc = [('enc/mlp0', OBS, U, 1, 1), ('enc/mlp1', U, U, 1, 1), ('enc/mlp2', U, U, 1, 1)]
  core = [('dynin0', D, Hd, 1, 1), ('dynin1', Z, Hd, 1, 1), ('dynin2', ACT, Hd, 1, 1),
          ('dynhid0', D // G + 3 * Hd, D // G, G, 1), ('dyngru', D // G, 3 * D // G, G, 0)]
  post = [('obs0', D + U, Hd, 1, 1), ('obslogit', Hd, Z, 1, 0)]
  prior = [('prior0', D, Hd, 1, 1), ('prior1', Hd, Hd, 1, 1), ('priorlogit', Hd, Z, 1, 0)]
  actor = [('pol0', D + Z, U, 1, 1), ('pol1', U, U, 1, 1), ('pol2', U, U, 1, 1),
           ('mean', U, ACT, 1, 0), ('stddev', U, ACT, 1, 0)]
  heads = {'reward': [('rew0', D + Z, U, 1, 1), ('rewout', U, BINS, 1, 0)],
           'continue': [('con0', D + Z, U, 1, 1), ('conout', U, 1, 1, 0)],
           'critic': [('val0', D + Z, U, 1, 1), ('val1', U, U, 1, 1), ('val2', U, U, 1, 1),
                      ('valout', U, BINS, 1, 0)]}
  return dict(encoder=enc, core=core, posterior=post, prior=prior, actor=actor, **heads)


def macs(layers):
  return sum(g * i * o for _, i, o, g, _ in layers)


def params(layers):
  return sum(g * (i * o + o) + (g * o if n else 0) for _, i, o, g, n in layers)


def dv3(preset):
  L = dv3_layers(*DV3_SIZES[preset])
  m = {k: macs(v) for k, v in L.items()}
  p = {k: params(v) for k, v in L.items()}
  B, H = DV3_IMAG['B'], DV3_IMAG['H']
  acting = m['encoder'] + m['core'] + m['posterior'] + m['actor']
  rollout_step = m['core'] + m['prior']
  imag = B * H * rollout_step + B * (H + 1) * m['actor']          # actor on the start state and every step
  heads = B * (H + 1) * (m['reward'] + m['continue'] + m['critic'])
  D, Hd, C, U = DV3_SIZES[preset]
  return dict(
      dims=dict(deter=D, hidden=Hd, stoch=DV3_S, classes=C, units=U, blocks=DV3_G),
      macs_per_call=m, params=p,
      acting=dict(macs=acting, params=p['encoder'] + p['core'] + p['posterior'] + p['actor'],
                  batch=1, serial_linear=3 + 2 + 4),
      imagination=dict(macs=imag, macs_with_heads=imag + heads, trajectories=B, steps=H,
                       macs_per_transition=rollout_step + m['actor'],
                       params=p['core'] + p['prior'] + p['actor'],
                       params_with_heads=p['core'] + p['prior'] + p['actor'] + p['reward'] + p['continue']
                       + p['critic'],
                       serial_linear=H * (3 + 3 + 4) + 4),   # per step: core 3, prior 3, actor 3 + head
      state_per_trajectory=D + DV3_S * C + ACT)


# ------------------------------------------------------------------ TD-MPC2 (332f19e common/__init__.py)

TD_SIZES = {1: dict(enc=256, mlp=384, latent=128, q=2), 5: dict(enc=256, mlp=512, latent=512, q=5),
            19: dict(enc=1024, mlp=1024, latent=768, q=5)}
TD_PLAN = dict(N=512, P=24, H=3, I=6, E=64)
TD_BINS = 101


def td_layers(enc, mlp, latent, q, enc_layers=2):
  e = [(OBS, enc)] + [(enc, enc)] * (enc_layers - 2) + [(enc, latent)]
  return dict(encoder=[(i, o, 1) for i, o in e],
              dynamics=[(latent + ACT, mlp, 1), (mlp, mlp, 1), (mlp, latent, 1)],
              reward=[(latent + ACT, mlp, 1), (mlp, mlp, 1), (mlp, TD_BINS, 0)],
              pi=[(latent, mlp, 1), (mlp, mlp, 1), (mlp, 2 * ACT, 0)],
              q_head=[(latent + ACT, mlp, 1), (mlp, mlp, 1), (mlp, TD_BINS, 0)])


def td(size):
  c = TD_SIZES[size]
  L = td_layers(c['enc'], c['mlp'], c['latent'], c['q'])
  m = {k: sum(i * o for i, o, _ in v) for k, v in L.items()}
  p = {k: sum(i * o + o + 2 * o * n for i, o, n in v) for k, v in L.items()}   # LayerNorm: weight + bias
  m['q_ensemble'], p['q_ensemble'] = c['q'] * m['q_head'], c['q'] * p['q_head']
  N, P, H, I = TD_PLAN['N'], TD_PLAN['P'], TD_PLAN['H'], TD_PLAN['I']
  calls = dict(encoder=1, pi=3 * P + I * N, dynamics=2 * P + I * H * N, reward=I * H * N, q_ensemble=I * N)
  by = {k: calls[k] * m[k] for k in calls}
  total = sum(by.values())
  return dict(dims=c, macs_per_call=m, params=p, calls=calls, macs_by_component=by,
              planning=dict(macs=total, params=sum(p[k] for k in calls), batch=N,
                            macs_per_transition=m['dynamics'] + m['reward'],
                            serial_linear=2 + 15 + I * (H * 3 + 3 + 3),
                            macs_2_q_heads=total - I * N * (c['q'] - 2) * m['q_head']),
              state_per_trajectory=c['latent'] + H * ACT + 1)


def check():
  d, t = dv3('size1m'), td(5)
  assert d['acting']['macs'] == 375_424, d['acting']['macs']
  assert d['acting']['params'] == 379_404, d['acting']['params']
  assert d['imagination']['macs'] == 4_850_319_360 + 817_889_280, d['imagination']['macs']   # fullstep/results/workload.md
  assert t['planning']['macs'] == 23_213_053_952, t['planning']['macs']
  assert t['planning']['params'] == 4_960_618, t['planning']['params']


def fmt(x):
  if x >= 1e9:
    return f'{x / 1e9:.2f} G'
  if x >= 1e6:
    return f'{x / 1e6:.2f} M'
  if x >= 1e3:
    return f'{x / 1e3:.1f} k'
  return f'{x:,.0f}'


def report(rows, sizes):
  L = ['# Computational complexity of the multiwm workloads', '',
       'Machine-written by `multiwm/eval/complexity.py`. Closed-form counts in the model dimensions, checked '
       'against the bundle counts for DreamerV3 size1m and TD-MPC2 5M. MAC = multiply-accumulate in a Linear '
       'layer; weights at 16 bit. Real time: DreamerV3 40 actions/s (dmc repeat 1), TD-MPC2 20 actions/s (repeat 2).', '',
       '## The three workloads (configurations we run)', '',
       '| | DreamerV3 acting | DreamerV3 imagination | TD-MPC2 planning |', '| --- | --- | --- | --- |']
  for name, vals in rows:
    L.append(f'| {name} | ' + ' | '.join(vals) + ' |')
  L += ['', '## Other model sizes (for matching weight sizes)', '',
        '| model | acting / rollout weights | MACs per invocation | weights (16 bit) |', '| --- | --- | --- | --- |']
  for name, w, mac, b in sizes:
    L.append(f'| {name} | {w} | {mac} | {b} |')
  return '\n'.join(L) + '\n'


def main(argv=None):
  ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
  ap.add_argument('--out', default=str(OUT))
  a = ap.parse_args(argv)
  check()
  d, t = dv3('size1m'), td(5)
  A, Im, P = d['acting'], d['imagination'], t['planning']
  rows = [
      ('invocation', ['1 action', '1 training step (1,024 x 15)', '1 action (512 x 3 x 6)']),
      ('MACs', [f'{A["macs"]:,}', f'{Im["macs"]:,} ({Im["macs_with_heads"]:,} with heads)', f'{P["macs"]:,}']),
      ('weights used (params)', [f'{A["params"]:,}', f'{Im["params"]:,} ({Im["params_with_heads"]:,} with heads)',
                                 f'{P["params"]:,}']),
      ('weights at 16 bit', [fmt(2 * A['params']) + 'B', fmt(2 * Im['params']) + 'B', fmt(2 * P['params']) + 'B']),
      ('independent trajectories', ['1', f'{Im["trajectories"]:,}', f'{P["batch"]} per iteration']),
      ('sequential steps', ['1', f'{Im["steps"]}', '3 per iteration x 6 iterations']),
      ('MACs per latent transition', [f'{A["macs"]:,}', f'{Im["macs_per_transition"]:,}',
                                      f'{P["macs_per_transition"]:,}']),
      ('MACs per weight (reuse)', [f'{A["macs"] / A["params"]:.2f}', f'{Im["macs"] / Im["params"]:,.0f}',
                                   f'{P["macs"] / P["params"]:,.0f}']),
      ('serial Linear stages', [f'{A["serial_linear"]}', f'{Im["serial_linear"]}', f'{P["serial_linear"]}']),
      ('state per trajectory (values)', [f'{d["state_per_trajectory"]}', f'{d["state_per_trajectory"]}',
                                         f'{t["state_per_trajectory"]}']),
      ('state of the whole batch (values)', [f'{d["state_per_trajectory"]}',
                                             f'{d["state_per_trajectory"] * Im["trajectories"]:,}',
                                             f'{t["state_per_trajectory"] * P["batch"]:,}']),
  ]
  sizes = []
  for pre in DV3_SIZES:
    x = dv3(pre)
    sizes.append((f'DreamerV3 {pre} acting', f'{x["acting"]["params"]:,}', f'{x["acting"]["macs"]:,} per action',
                  fmt(2 * x['acting']['params']) + 'B'))
    sizes.append((f'DreamerV3 {pre} imagination', f'{x["imagination"]["params"]:,}',
                  f'{x["imagination"]["macs"] / 1e9:.2f} G per training step', fmt(2 * x['imagination']['params']) + 'B'))
  for s in TD_SIZES:
    x = td(s)
    sizes.append((f'TD-MPC2 {s}M planning', f'{x["planning"]["params"]:,}',
                  f'{x["planning"]["macs"] / 1e9:.2f} G per action ({x["planning"]["macs_2_q_heads"] / 1e9:.2f} G with 2 Q heads)',
                  fmt(2 * x['planning']['params']) + 'B'))
  md = report(rows, sizes)
  out = pathlib.Path(a.out)
  out.parent.mkdir(parents=True, exist_ok=True)
  out.with_suffix('.md').write_text(md)
  out.with_suffix('.json').write_text(json.dumps(dict(dreamerv3={p: dv3(p) for p in DV3_SIZES},
                                                      tdmpc2={s: td(s) for s in TD_SIZES}), indent=1) + '\n')
  print(md)


if __name__ == '__main__':
  main()
