"""Step 1 numerics checks and report (docs/RSSM_team_plan.md §3.1, §6 Step 1).

python -m golden.numerics   writes results/step1/numerics.{json,md}
The pytest suite (golden/tests) asserts on the same functions.
"""
import json
import pathlib

import numpy as np

from golden import fixed, float_ref, host
from golden import params as P

REPO = pathlib.Path(__file__).resolve().parents[1]
TANH_MAX_ERR = 4.0e-4
SIGMOID_MAX_ERR = 3.1e-4
ONE_STEP_MAX_ERR = 2.0 ** -9
DREAMER_TOL = 1e-5
SMOKE_SEEDS = range(8)


def activation_errors():
  """Exhaustive sweep over all 65,536 Q4.11 inputs: max |fixed - float| for tanh and sigmoid."""
  x = np.arange(-(1 << 15), 1 << 15, dtype=np.int64)
  xf = x / float(1 << P.PRE_FRAC)
  t = np.abs(fixed.tanh_fx(x) / float(1 << P.ACT_FRAC) - np.tanh(xf))
  s = np.abs(fixed.sigmoid_fx(x) / float(1 << P.ACT_FRAC) - 1.0 / (1.0 + np.exp(-xf)))
  return {'inputs': int(x.size),
          'tanh_max_err': float(t.max()), 'tanh_argmax_q411': int(x[t.argmax()]),
          'sigmoid_max_err': float(s.max()), 'sigmoid_argmax_q411': int(x[s.argmax()])}


def tanh_monotonicity():
  """Where tanh_fx decreases between consecutive Q4.11 inputs (x >= 0; tanh_fx is odd)."""
  x = np.arange(0, (1 << 15) - 1, dtype=np.int64)
  y = fixed.tanh_fx(x)
  drop = y[1:] < y[:-1]
  idx = x[:-1][drop]
  return {'dips_per_sign': int(drop.sum()), 'max_dip_lsb': int((y[:-1] - y[1:])[drop].max()) if drop.any() else 0,
          'after_segments': [int(i >> P.TANH_SEG_SHIFT) for i in idx],
          'at_segment_boundaries': bool(all(((i + 1) & P.TANH_OFF_MASK) == 0 for i in idx))}


def synthetic_block(seed, n=64):
  """Synthetic inputs at realistic scales for one block (seed-deterministic).

  x: SiLU of unit-RMS Gaussians (the dynhid0 output is RMS-normalized, then SiLU).
  W: N(0, 0.15^2) (wider than DreamerV3's init std ~0.05, as after training).
  b: N(0, 0.5^2). h: uniform(-0.95, 0.95).
  """
  rng = np.random.default_rng(1000 + seed)
  z = rng.normal(0, 1, (n, P.B)).astype(np.float32)
  x = host.silu(z)
  W = rng.normal(0, 0.15, (P.B, 3 * P.B)).astype(np.float32)
  b = rng.normal(0, 0.5, 3 * P.B).astype(np.float32)
  h = rng.uniform(-0.95, 0.95, (n, P.B)).astype(np.float32)
  return x, h, W, b


def one_step_error(seed):
  """Fixed vs float one-step error in h on synthetic data; also the input/accumulator ranges."""
  x, h, W, b = synthetic_block(seed)
  Wq, bq = fixed.quantize_block_params(W, b)
  hq_new, internals = fixed.kernel_fx(fixed.q_x(x), fixed.q_h(h), Wq, bq, return_internals=True)
  h_float = float_ref.gru_block_step(x, h, W, b)
  err = np.abs(hq_new / float(1 << P.H_FRAC) - h_float)
  return {'seed': seed, 'max_err': float(err.max()), 'mean_err': float(err.mean()),
          'max_abs_x': float(np.abs(x).max()), 'max_abs_w': float(np.abs(W).max()),
          'acc_peak_real': internals['acc_peak'] / float(1 << P.ACC_FRAC)}


def dreamer_equivalence(seed=0):
  """Max |host.core_step - RSSM._core| over 16 random inputs, per block."""
  from golden import dreamer_ref
  params, deter, stoch, action, ref = dreamer_ref.random_case(seed)
  p = {n: params['dyn/' + n] for n in host.PARAM_NAMES}
  ours = host.core_step(deter, stoch, action, p)
  per_block = np.abs(ours - ref).reshape(len(ref), P.BLOCKS, P.B).max(axis=(0, 2))
  return {'seed': seed, 'batch': int(len(ref)), 'max_abs_diff_per_block': [float(v) for v in per_block],
          'max_abs_diff': float(per_block.max())}


def report():
  act = activation_errors()
  mono = tanh_monotonicity()
  smoke = [one_step_error(s) for s in SMOKE_SEEDS]
  dream = dreamer_equivalence()
  result = {
      'activations': act,
      'tanh_monotonicity': mono,
      'one_step_synthetic': smoke,
      'dreamer_core': dream,
      'limits': {'tanh': TANH_MAX_ERR, 'sigmoid': SIGMOID_MAX_ERR, 'one_step': ONE_STEP_MAX_ERR,
                 'dreamer_core': DREAMER_TOL},
  }
  worst = max(s['max_err'] for s in smoke)
  result['pass'] = (act['tanh_max_err'] <= TANH_MAX_ERR and act['sigmoid_max_err'] <= SIGMOID_MAX_ERR
                    and worst <= ONE_STEP_MAX_ERR and dream['max_abs_diff'] <= DREAMER_TOL)
  out = REPO / 'results' / 'step1'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'numerics.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Step 1 numerics', '', 'Machine-written by `python -m golden.numerics`.', '',
        '| Check | Measured | Limit | Result |', '| --- | --- | --- | --- |',
        f"| float_ref + host.core_step vs RSSM._core (max abs diff, 8 blocks, batch {dream['batch']}) | "
        f"{dream['max_abs_diff']:.3g} | {DREAMER_TOL:g} | {'PASS' if dream['max_abs_diff'] <= DREAMER_TOL else 'FAIL'} |",
        f"| tanh, all {act['inputs']} Q4.11 inputs (max abs err) | {act['tanh_max_err']:.4g} | {TANH_MAX_ERR:g} | "
        f"{'PASS' if act['tanh_max_err'] <= TANH_MAX_ERR else 'FAIL'} |",
        f"| sigmoid, all {act['inputs']} Q4.11 inputs (max abs err) | {act['sigmoid_max_err']:.4g} | "
        f"{SIGMOID_MAX_ERR:g} | {'PASS' if act['sigmoid_max_err'] <= SIGMOID_MAX_ERR else 'FAIL'} |",
        f"| one-step h, fixed vs float, synthetic ({len(smoke)} seeds x 64 x B) | {worst:.4g} | "
        f"{ONE_STEP_MAX_ERR:.4g} (2^-9) | {'PASS' if worst <= ONE_STEP_MAX_ERR else 'FAIL'} |",
        '', f"**Overall: {'PASS' if result['pass'] else 'FAIL'}**", '',
        '## tanh_fx monotonicity (reported, not a pass criterion)', '',
        f"tanh_fx decreases {mono['dips_per_sign']} times per sign between consecutive Q4.11 inputs, by at most "
        f"{mono['max_dip_lsb']} LSB, after segments {', '.join(map(str, mono['after_segments']))}"
        f"{' (all at segment boundaries)' if mono['at_segment_boundaries'] else ''}: there the rounded base and "
        'slope put the end of a segment above the next base. sigmoid_fx inherits them.', '']
  (out / 'numerics.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return result


if __name__ == '__main__':
  raise SystemExit(0 if report()['pass'] else 1)
