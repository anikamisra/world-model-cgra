"""Accuracy report on the committed vectors (spec §3.1, §3.2, §6 Step 2).

Usage (repo root): .venv/bin/python workload/accuracy_report.py
Writes results/step2/accuracy.{json,md}; exits 1 if a check fails.

(a) Reproduction, real files (imagine + observe), all within 1e-5 max abs difference:
      golden.float_ref reproduces the dumped `pre` and `h_out` from the dumped x, h_in, W, b;
      golden.host.host_f32 (params/size1m_core_params.npz) reproduces the dumped `x` from h_in,
      stoch and action.
    Directed files: float_ref reproduces `pre` and `h_out` (they have no host inputs).
(b) Fixed point (golden.fixed) vs the float32 dump, real files, against the §3.1 targets:
      one step:  h' = kernel_fx(Q4.11(x), Q0.15(h_in), Wq, bq) vs h_out, every dumped step
                 (each imagine step counts as an independent one-step test); target <= 2^-9.
      closed loop: golden.fixed.rollout_fx from h_in[0] with stoch/action teacher-forced (§3.2),
                 vs h_out[t] for t = 1..15, imagine files. Each rollout's error is its max over
                 the 15 steps; targets (spec §3.1, change 8): median over rollouts <= 2^-6 and
                 every rollout <= 2^-5. The 90th percentile is reported too.
    Directed files are reported (one step and closed loop on their own x), not checked: they
    saturate on purpose.
"""
import json
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
from golden import fixed, float_ref, host  # noqa: E402
from golden import params as P  # noqa: E402
import vectorlib  # noqa: E402

REPRO_TOL = 1e-5
ONE_STEP_TARGET = 2.0 ** -9
ROLLOUT_MEDIAN_TARGET = 2.0 ** -6
ROLLOUT_MAX_TARGET = 2.0 ** -5


def cpu_name():
  try:
    return next(l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name'))
  except (OSError, StopIteration):
    import platform
    return platform.processor() or platform.machine()


def float_repro(d):
  """Max abs diff of float_ref's pre and h_out vs the dump, over all steps and blocks."""
  T = d['x'].shape[0]
  pre_err = h_err = 0.0
  for k in range(P.BLOCKS):
    h_new, g = float_ref.gru_block_step(d['x'][:, k], d['h_in'][:, k], d['W'][k], d['b'][k],
                                        return_preacts=True)
    pre_err = max(pre_err, float(np.abs(g - d['pre'][:, k]).max()))
    h_err = max(h_err, float(np.abs(h_new - d['h_out'][:, k]).max()))
  return pre_err, h_err, T


def host_repro(d, core):
  x = host.host_f32(d['h_in'].reshape(len(d['h_in']), -1), d['stoch'], d['action'], core)
  return float(np.abs(x - d['x']).max())


def quantized_params(d):
  q = [fixed.quantize_block_params(d['W'][k], d['b'][k]) for k in range(P.BLOCKS)]
  return np.stack([w for w, _ in q]), np.stack([b for _, b in q])


def one_step_errors(d, Wq, bq):
  """Per step: max abs error of the fixed one-step h vs the dumped h_out (all blocks)."""
  errs = []
  for t in range(d['x'].shape[0]):
    hq = fixed.step_all_blocks(fixed.q_x(d['x'][t]), fixed.q_h(d['h_in'][t]), Wq, bq)
    errs.append(float(np.abs(fixed.dequantize(hq, P.H_FRAC) - d['h_out'][t]).max()))
  return errs


def rollout_errors(d, Wq, bq, core=None):
  """Per step t: max abs error of the closed-loop fixed h_t vs the dumped h_out[t]."""
  if core is None:  # directed: the given x drives the kernel
    out = fixed.rollout_fx(d['h_in'][0], None, None, Wq, bq, None, x_given=d['x'])
  else:
    out = fixed.rollout_fx(d['h_in'][0], d['stoch'], d['action'], Wq, bq, core)
  return [float(np.abs(fixed.dequantize(out['h'][t], P.H_FRAC) - d['h_out'][t]).max())
          for t in range(len(out['h']))]


def main():
  core, meta = vectorlib.core_params()
  rows, checks = [], {}
  real_files = vectorlib.files('imagine') + vectorlib.files('observe')
  agg = dict(pre=0.0, h_out=0.0, x=0.0, one_step=0.0, one_step_steps=0, rollout_files=0)
  per_rollout, final = [], []
  ckpts = set()
  for path in real_files + vectorlib.files('directed'):
    d = vectorlib.load(path)
    source = path.parent.name
    pre_err, h_err, T = float_repro(d)
    Wq, bq = quantized_params(d)
    one = one_step_errors(d, Wq, bq)
    row = dict(file=str(path.relative_to(REPO)), source=source, T=T, pre_repro=pre_err,
               h_out_repro=h_err, one_step_max=max(one))
    if source == 'directed':
      if T > 1:
        roll = rollout_errors(d, Wq, bq)
        row.update(rollout_max=max(roll), rollout_final=roll[-1])
    else:
      ckpts.add(str(d['checkpoint_sha256']))
      row['x_repro'] = host_repro(d, core)
      agg['x'] = max(agg['x'], row['x_repro'])
      agg['pre'] = max(agg['pre'], pre_err)
      agg['h_out'] = max(agg['h_out'], h_err)
      agg['one_step'] = max(agg['one_step'], row['one_step_max'])
      agg['one_step_steps'] += T
      if source == 'imagine':
        roll = rollout_errors(d, Wq, bq, core)
        row.update(rollout_max=max(roll), rollout_final=roll[-1], rollout_per_step=roll)
        per_rollout.append(row['rollout_max'])
        final.append(row['rollout_final'])
        agg['rollout_files'] += 1
    rows.append(row)

  if per_rollout:
    agg.update(rollout_max=float(np.max(per_rollout)), rollout_p90=float(np.percentile(per_rollout, 90)),
               rollout_median=float(np.median(per_rollout)), rollout_final_max=float(np.max(final)),
               rollouts_over_2m6=int(np.sum(np.asarray(per_rollout) > 2.0 ** -6)))
  params_ckpt = str(meta['checkpoint_sha256'])
  checks = {
      'real_vectors_present': bool(real_files) and agg['rollout_files'] > 0,
      'checkpoint_matches_params': ckpts == {params_ckpt},
      'a_pre_repro': agg['pre'] <= REPRO_TOL,
      'a_h_out_repro': agg['h_out'] <= REPRO_TOL,
      'a_x_repro_host_f32': agg['x'] <= REPRO_TOL,
      'a_directed_repro': all(r['pre_repro'] <= REPRO_TOL and r['h_out_repro'] <= REPRO_TOL
                              for r in rows if r['source'] == 'directed'),
      'b_one_step': agg['one_step'] <= ONE_STEP_TARGET,
      'b_rollout_15_median': bool(per_rollout) and agg['rollout_median'] <= ROLLOUT_MEDIAN_TARGET,
      'b_rollout_15_every': bool(per_rollout) and agg['rollout_max'] <= ROLLOUT_MAX_TARGET,
  }
  result = dict(targets=dict(repro=REPRO_TOL, one_step=ONE_STEP_TARGET, rollout_median=ROLLOUT_MEDIAN_TARGET,
                             rollout_every=ROLLOUT_MAX_TARGET),
                machine=cpu_name(), checkpoint_sha256=params_ckpt, real=agg, checks=checks,
                passed=all(checks.values()), files=rows)
  out = REPO / 'results' / 'step2'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'accuracy.json').write_text(json.dumps(result, indent=2) + '\n')

  n_img = agg['rollout_files']
  md = ['# Accuracy report (Step 2)', '',
        'Machine-written by `workload/accuracy_report.py` from the committed vectors and '
        '`params/size1m_core_params.npz`', f'(checkpoint `{params_ckpt[:16]}`), on {result["machine"]}.',
        'The host model accumulates in a fixed order (spec §3.2), so the report is the same on every run of a '
        'machine; a 15-step rollout would amplify any last-bit difference that another CPU or NumPy build '
        'introduces (e.g. in exp or tanh).', '',
        '## Real data (imagine + observe)', '',
        '| Check | Max abs error | Target | Pass |', '| --- | --- | --- | --- |',
        f"| (a) float_ref reproduces `pre` | {agg['pre']:.3g} | <= 1e-5 | {checks['a_pre_repro']} |",
        f"| (a) float_ref reproduces `h_out` | {agg['h_out']:.3g} | <= 1e-5 | {checks['a_h_out_repro']} |",
        f"| (a) host_f32 reproduces `x` | {agg['x']:.3g} | <= 1e-5 | {checks['a_x_repro_host_f32']} |",
        f"| (b) fixed vs float, one step ({agg['one_step_steps']} steps) | {agg['one_step']:.3g} "
        f"(= 2^{np.log2(max(agg['one_step'], 1e-30)):.2f}) | <= 2^-9 = {ONE_STEP_TARGET:.4g} | {checks['b_one_step']} |",
        f"| (b) 15-step closed loop ({n_img} rollouts; per rollout: max over its steps), median | "
        f"{agg.get('rollout_median', float('nan')):.3g} | <= 2^-6 = {ROLLOUT_MEDIAN_TARGET:.4g} | {checks['b_rollout_15_median']} |",
        f"| (b) same, every rollout (max) | {agg.get('rollout_max', float('nan')):.3g} "
        f"(= 2^{np.log2(max(agg.get('rollout_max', 1e-30), 1e-30)):.2f}) | <= 2^-5 = {ROLLOUT_MAX_TARGET:.4g} | {checks['b_rollout_15_every']} |",
        f"| (b) same, 90th percentile | {agg.get('rollout_p90', float('nan')):.3g} | (reported) | |",
        f"| (b) same, rollouts above 2^-6 | {agg.get('rollouts_over_2m6', 0)} of {n_img} | (reported) | |",
        f"| (b) same, at step 15 only (max) | {agg.get('rollout_final_max', float('nan')):.3g} | (reported) | |", '',
        'Why the closed-loop target is a median plus a 2^-5 bound: `results/step2/accuracy_ablation.md`.', '']
  if n_img:
    per_step = np.array([r['rollout_per_step'] for r in rows if 'rollout_per_step' in r])
    md += ['Closed-loop error by step (max over rollouts):', '',
           '| Step | ' + ' | '.join(str(t + 1) for t in range(per_step.shape[1])) + ' |',
           '| --- ' * (per_step.shape[1] + 1) + '|',
           '| Max abs error | ' + ' | '.join(f'{v:.2e}' for v in per_step.max(0)) + ' |', '']
  md += ['## Directed files (reported, not checked against the targets)', '',
         '| File | T | float repro (pre, h_out) | fixed one step | fixed closed loop (max) |',
         '| --- | --- | --- | --- | --- |']
  for r in rows:
    if r['source'] == 'directed':
      loop = f"{r['rollout_max']:.3g}" if 'rollout_max' in r else '-'
      md.append(f"| `{pathlib.Path(r['file']).name}` | {r['T']} | {r['pre_repro']:.2g}, {r['h_out_repro']:.2g} "
                f"| {r['one_step_max']:.3g} | {loop} |")
  md += ['', '| Check | Pass |', '| --- | --- |'] + [f'| {k} | {v} |' for k, v in checks.items()]
  md += ['', f"**{'All checks pass' if result['passed'] else 'CHECK FAILED'}**", '']
  (out / 'accuracy.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if result['passed'] else 1


if __name__ == '__main__':
  sys.exit(main())
