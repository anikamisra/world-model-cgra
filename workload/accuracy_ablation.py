"""Where the 15-step closed-loop error comes from: an ablation over the §3.1 quantizations (Step 2).

Usage (repo root): .venv/bin/python workload/accuracy_ablation.py
Writes results/step2/accuracy_ablation.{json,md}. Evidence for spec §10 change 8 (the closed-loop
accuracy target); nothing here is a pass criterion.

Every rung runs the closed loop of spec §3.2 on all committed imagine files (h from h_in[0],
stoch/action teacher-forced, x from golden.host.host_f32 on the previous h) and compares h with
the dumped float32 h_out. A rollout's error is its max abs error over its 15 steps.
The GRU step is written with float64 arithmetic on fixed-point values. Every rung stores h in
Q0.15 after each step; the rungs then add the §3.1 quantizations one at a time:
  F0  float64 step                        F3  + gate pre-activations -> Q4.11 (requantized)
  F1  + x -> Q4.11                        F4  + r, c, u -> Q0.15 and r*c -> Q4.11 (exact activations)
  F2  + W, b (-1 folded) -> Q2.13         F5  + piecewise-linear tanh/sigmoid = the spec kernel
F5 is checked to equal golden.fixed.rollout_fx bit for bit (all products and sums of these
dyadic values are exact in float64). Variants of F5: the spec's fallback 1 (256 tanh segments
of width 1/32), 24-bit Q2.21 weights, and single quantizations on top of F0. The spec's
fallback 2 (Q1.14 weights) only applies if every |W| < 2; the max |W| is reported.
"""
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
from golden import fixed, host  # noqa: E402
from golden import params as P  # noqa: E402
import vectorlib  # noqa: E402
from accuracy_report import cpu_name, quantized_params  # noqa: E402

B = P.B


def Q(v, frac, bits=16):
  return fixed.quantize(v, frac, bits) / float(1 << frac)


def pwl_tanh_table(seg_log2):
  """Spec-style tanh table with segments of width 2^-seg_log2 over [0, 8) (seg_log2 = 4: spec)."""
  n = 8 << seg_log2
  t = np.tanh(np.arange(n + 1) / float(1 << seg_log2))
  base = np.minimum(np.round(t[:-1] * 32768), 32767).astype(np.int64)
  slope = np.minimum(np.round((t[1:] - t[:-1]) * (1 << seg_log2) * 32768), 32767).astype(np.int64)
  shift = P.PRE_FRAC - seg_log2

  def tanh_fx(x):  # Q4.11 int -> Q0.15 int, as golden.fixed.tanh_fx
    x = np.asarray(x, np.int64)
    a = np.abs(x)
    i = a >> shift
    off = a & ((1 << shift) - 1)
    ic = np.minimum(i, n - 1)
    mag = np.where(i >= n, 32767, np.minimum(base[ic] + fixed.rnd_shift(slope[ic] * off, 11), 32767))
    return np.where(x < 0, -mag, mag)
  return tanh_fx


def make_step(qx=False, w_frac=None, qpre=False, qgate=False, pwl_seg_log2=None):
  tanh_fx = pwl_tanh_table(pwl_seg_log2) if pwl_seg_log2 is not None else None

  def tanh_pwl(v):
    return tanh_fx(fixed.quantize(v, 11, 16)) / 32768.0

  def sig_pwl(v):
    t = tanh_fx(fixed.rnd_shift(fixed.quantize(v, 11, 16), 1))
    return fixed.sat(fixed.rnd_shift(t, 1) + P.SIGMOID_HALF, 16) / 32768.0

  def step(x, h, W, b):
    if qx:
      x = Q(x, P.X_FRAC)
    bf = fixed.fold_bias(b)
    if w_frac is not None:
      bits = 16 if w_frac == P.W_FRAC else w_frac + 3
      W, bf = Q(W, w_frac, bits), Q(bf, w_frac, bits)
    x64, W64 = np.asarray(x, np.float64), np.asarray(W, np.float64)
    pre = np.zeros(W64.shape[1])
    for i in range(W64.shape[0]):  # fixed order: no BLAS thread-count dependence
      pre += x64[i] * W64[i]
    pre = pre + bf
    if qpre:
      pre = Q(pre, P.PRE_FRAC)
    pr, pc, pu = pre[:B], pre[B:2 * B], pre[2 * B:]
    if tanh_fx is not None:
      r = sig_pwl(pr)
      c = tanh_pwl(Q(r * pc, P.PRE_FRAC))
      u = sig_pwl(pu)
    else:
      sig = lambda v: 1.0 / (1.0 + np.exp(-v))  # noqa: E731
      r = Q(sig(pr), 15) if qgate else sig(pr)
      rc = Q(r * pc, P.PRE_FRAC) if qgate else r * pc
      c = Q(np.tanh(rc), 15) if qgate else np.tanh(rc)
      u = Q(sig(pu), 15) if qgate else sig(pu)
    return Q(h + u * (c - h), P.H_FRAC)
  return step


def rollout(d, core, step):
  h = Q(d['h_in'][0], P.H_FRAC)
  errs = []
  for t in range(len(d['x'])):
    x = host.host_f32(h.reshape(1, -1).astype(np.float32), d['stoch'][t][None], d['action'][t][None], core)[0]
    h = np.stack([step(x[k], h[k], d['W'][k], d['b'][k]) for k in range(P.BLOCKS)])
    errs.append(float(np.abs(h - d['h_out'][t]).max()))
  return errs, h


RUNGS = [
    ('F0', 'float64 step, h stored as Q0.15', dict()),
    ('F1', 'F0 + x -> Q4.11', dict(qx=True)),
    ('F2', 'F1 + W, b -> Q2.13', dict(qx=True, w_frac=13)),
    ('F3', 'F2 + pre-activations -> Q4.11', dict(qx=True, w_frac=13, qpre=True)),
    ('F4', 'F3 + r, c, u -> Q0.15, r*c -> Q4.11 (exact activations)', dict(qx=True, w_frac=13, qpre=True, qgate=True)),
    ('F5', 'F4 + PWL tanh/sigmoid, 128 segments = spec kernel', dict(qx=True, w_frac=13, qpre=True, qgate=True, pwl_seg_log2=4)),
    ('F5-tanh256', 'spec kernel with 256 tanh segments (spec fallback 1)', dict(qx=True, w_frac=13, qpre=True, qgate=True, pwl_seg_log2=5)),
    ('F5-W24', 'spec kernel with 24-bit Q2.21 weights', dict(qx=True, w_frac=21, qpre=True, qgate=True, pwl_seg_log2=4)),
    ('F0+W', 'F0 + W, b -> Q2.13 only', dict(w_frac=13)),
    ('F0+pre', 'F0 + pre-activations -> Q4.11 only', dict(qpre=True)),
]


def main():
  core, meta = vectorlib.core_params()
  files = vectorlib.files('imagine')
  data = [vectorlib.load(f) for f in files]
  max_w = max(float(np.abs(d['W']).max()) for d in data)
  rows = []
  for key, label, kw in RUNGS:
    step = make_step(**kw)
    per, finals = [], []
    for d in data:
      errs, h_last = rollout(d, core, step)
      per.append(max(errs))
      finals.append(h_last)
      if key == 'F5':  # anchor: the float64 formulation equals the integer golden model
        Wq, bq = quantized_params(d)
        ref = fixed.rollout_fx(d['h_in'][0], d['stoch'], d['action'], Wq, bq, core)['h'][-1]
        assert np.array_equal(fixed.quantize(h_last, P.H_FRAC, 16), ref), 'F5 != golden.fixed.rollout_fx'
    per = np.asarray(per)
    rows.append(dict(rung=key, label=label, max=float(per.max()), p90=float(np.percentile(per, 90)),
                     median=float(np.median(per)), over_2m6=int((per > 2 ** -6).sum()),
                     over_2m5=int((per > 2 ** -5).sum()), per_rollout=per.tolist()))
    print(f"{key:11s} max {per.max():.4f} p90 {np.percentile(per, 90):.4f} median {np.median(per):.4f}", flush=True)

  result = dict(machine=cpu_name(), rollouts=len(files), checkpoint_sha256=str(meta['checkpoint_sha256']),
                max_abs_w=max_w, q114_applicable=max_w < 2.0, rows=rows)
  out = REPO / 'results' / 'step2'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'accuracy_ablation.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Closed-loop error ablation (Step 2)', '',
        f'Machine-written by `workload/accuracy_ablation.py` on {result["machine"]}: {len(files)} committed imagine '
        'rollouts, 15 closed-loop steps each (spec §3.2). Per rollout: max abs error of h over its steps vs the '
        'float32 dump. Rung F5 equals `golden.fixed.rollout_fx` bit for bit (asserted).', '',
        '| Rung | What is quantized | Max | p90 | Median | Rollouts > 2^-6 | Rollouts > 2^-5 |',
        '| --- | --- | --- | --- | --- | --- | --- |']
  md += [f"| {r['rung']} | {r['label']} | {r['max']:.4f} | {r['p90']:.4f} | {r['median']:.4f} | "
         f"{r['over_2m6']} | {r['over_2m5']} |" for r in rows]
  md += ['', f"Max |W| over the dumped weights: {max_w:.4f}, so the spec's fallback 2 (Q1.14 weights, needs every "
         f"|W| < 2) is {'applicable' if max_w < 2 else 'not applicable'}.", '',
         'Thresholds: 2^-6 = 0.015625, 2^-5 = 0.03125.', '']
  (out / 'accuracy_ablation.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
