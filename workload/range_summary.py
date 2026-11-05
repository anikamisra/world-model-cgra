"""Range summary of the committed vectors against the §3.1 format triggers (Step 2).

Usage (repo root): .venv/bin/python workload/range_summary.py
Writes results/step2/range_summary.{json,md}; exits 1 if any trigger fires.

Real data (imagine + observe files) checked against the triggers of spec §3.1:
  x (Q4.11):                 revisit if max |x| >= 16
  W, b (Q2.13, -1 folded):   revisit if any value reaches 4 in magnitude
  accumulator (Q7.24):       revisit if a partial sum reaches 128
Partial sums are the running sums b + sum_{i<=n} x_i W_ij (bias first, i = 0..B-1) in float64 from
the dumped float x, and in exact integers (golden.fixed.accumulate) from the quantized dumped x and
from the closed-loop x the RTL is driven with (spec §3.2: golden.host.host_f32 on the fixed-point h,
golden.fixed.rollout_fx; for directed files the given x). The gate pre-activation row is the float
dump's `pre`, DreamerV3's x W + b with the checkpoint bias (the update gate before its -1).
The directed files are crafted to hit the limits on purpose and are reported separately.
"""
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
from golden import fixed  # noqa: E402
from golden import params as P  # noqa: E402
import vectorlib  # noqa: E402

LIMITS = {'x': 16.0, 'w': 4.0, 'b_folded': 4.0, 'acc_partial': 128.0}


def partial_peak_float(x, W, b_folded):
  """Max |running partial sum| over i for x [N, B], W [B, 3B], b [3B], in float64."""
  terms = np.asarray(x, np.float64)[:, :, None] * np.asarray(W, np.float64)[None]  # [N, B, 3B]
  run = np.cumsum(terms, axis=1) + np.asarray(b_folded, np.float64)[None, None]
  return float(max(np.abs(run).max(), np.abs(b_folded).max()))


def summarize(paths, core=None):
  s = dict(files=len(paths), steps=0, max_abs_x=0.0, max_abs_x_closed_loop=0.0, max_abs_w=0.0, max_abs_b_folded=0.0,
           max_abs_acc_partial_float=0.0, max_abs_acc_partial_fixed=0.0, max_abs_acc_partial_closed_loop=0.0,
           max_abs_pre=0.0, max_abs_h=0.0, checkpoint_sha256=set())
  for path in paths:
    d = vectorlib.load(path)
    x, W, b = d['x'], d['W'], d['b']
    s['steps'] += int(x.shape[0])
    s['checkpoint_sha256'].add(str(d.get('checkpoint_sha256', '')))
    s['max_abs_x'] = max(s['max_abs_x'], float(np.abs(x).max()))
    s['max_abs_w'] = max(s['max_abs_w'], float(np.abs(W).max()))
    s['max_abs_pre'] = max(s['max_abs_pre'], float(np.abs(d['pre']).max()))
    s['max_abs_h'] = max(s['max_abs_h'], float(np.abs(d['h_out']).max()), float(np.abs(d['h_in']).max()))
    for k in range(P.BLOCKS):
      bf = fixed.fold_bias(b[k])
      s['max_abs_b_folded'] = max(s['max_abs_b_folded'], float(np.abs(bf).max()))
      xk = x[:, k].reshape(-1, P.B)
      s['max_abs_acc_partial_float'] = max(s['max_abs_acc_partial_float'], partial_peak_float(xk, W[k], bf))
      _, peak = fixed.accumulate(fixed.q_x(xk), fixed.q_w(W[k]), fixed.q_w(bf))
      s['max_abs_acc_partial_fixed'] = max(s['max_abs_acc_partial_fixed'], peak / float(1 << P.ACC_FRAC))
    # the closed loop the RTL replays (golden/npz2hex.py)
    Wq = np.stack([fixed.q_w(W[k]) for k in range(P.BLOCKS)])
    bq = np.stack([fixed.q_w(fixed.fold_bias(b[k])) for k in range(P.BLOCKS)])
    if 'stoch' in d:
      xq = fixed.rollout_fx(d['h_in'][0], d['stoch'], d['action'], Wq, bq, core)['xq']
    else:
      xq = fixed.q_x(x)
    s['max_abs_x_closed_loop'] = max(s['max_abs_x_closed_loop'], float(np.abs(xq).max()) / (1 << P.X_FRAC))
    for k in range(P.BLOCKS):
      _, peak = fixed.accumulate(xq[:, k], Wq[k], bq[k])
      s['max_abs_acc_partial_closed_loop'] = max(s['max_abs_acc_partial_closed_loop'], peak / float(1 << P.ACC_FRAC))
  s['checkpoint_sha256'] = sorted(s['checkpoint_sha256'])
  return s


def triggers(s):
  return {
      'x_reaches_16': max(s['max_abs_x'], s['max_abs_x_closed_loop']) >= LIMITS['x'],
      'w_reaches_4': s['max_abs_w'] >= LIMITS['w'],
      'b_folded_reaches_4': s['max_abs_b_folded'] >= LIMITS['b_folded'],
      'acc_partial_reaches_128': max(s['max_abs_acc_partial_float'], s['max_abs_acc_partial_fixed'],
                                     s['max_abs_acc_partial_closed_loop']) >= LIMITS['acc_partial'],
  }


def main():
  core, _ = vectorlib.core_params()
  real = summarize(vectorlib.files('imagine') + vectorlib.files('observe'), core)
  directed = summarize(vectorlib.files('directed'))
  fired = triggers(real)
  result = dict(real=real, directed=directed, limits=LIMITS, triggers=fired, pass_=not any(fired.values()))
  result['pass'] = result.pop('pass_')
  out = REPO / 'results' / 'step2'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'range_summary.json').write_text(json.dumps(result, indent=2) + '\n')
  rows = [('max abs x (float dump)', 'max_abs_x', 'x'), ('max abs x (closed loop, Q4.11)', 'max_abs_x_closed_loop', 'x'),
          ('max abs W', 'max_abs_w', 'w'), ('max abs b (-1 folded)', 'max_abs_b_folded', 'b_folded'),
          ('max abs accumulator partial sum (float, dumped x)', 'max_abs_acc_partial_float', 'acc_partial'),
          ('max abs accumulator partial sum (fixed, dumped x)', 'max_abs_acc_partial_fixed', 'acc_partial'),
          ('max abs accumulator partial sum (fixed, closed-loop x)', 'max_abs_acc_partial_closed_loop', 'acc_partial'),
          ('max abs gate pre-activation (float dump, checkpoint bias)', 'max_abs_pre', None),
          ('max abs h', 'max_abs_h', None)]
  md = ['# Range summary (Step 2)', '', 'Machine-written by `workload/range_summary.py` from the committed vectors.',
        '', f"Real data: {real['files']} files, {real['steps']} steps x {P.BLOCKS} blocks "
        f"(checkpoint {', '.join(c[:12] for c in real['checkpoint_sha256'])}). "
        f"Directed: {directed['files']} files (crafted to hit the limits; not checked against triggers).", '',
        '| Quantity | Real data | Trigger (spec §3.1) | Directed |', '| --- | --- | --- | --- |']
  for label, key, lim in rows:
    trig = f'>= {LIMITS[lim]:g}' if lim else '-'
    md.append(f'| {label} | {real[key]:.4f} | {trig} | {directed[key]:.4f} |')
  md += ['', '| Trigger | Fired |', '| --- | --- |'] + [f'| {k} | {v} |' for k, v in fired.items()]
  md += ['', f"**{'Within all triggers' if result['pass'] else 'TRIGGER FIRED: stop and report'}**", '']
  (out / 'range_summary.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if result['pass'] else 1


if __name__ == '__main__':
  sys.exit(main())
