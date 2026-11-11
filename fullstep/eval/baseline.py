"""Software baseline: DreamerV3's full acting step (Agent.policy) on this machine's CPU, batch 1.

Times the jitted policy function (encoder, RSSM.observe with posterior sampling, actor and action
sampling) with device-resident inputs, so it measures the same work as one array step. The noise
is injected (fullstep.golden.dreamer_ref), which costs the same as DreamerV3's own samplers.

Usage: python -m fullstep.eval.baseline [--iters 2000]  ->  fullstep/results/baseline.{json,md}
"""
import argparse
import json
import os
import pathlib
import platform
import time

import numpy as np

from fullstep.golden import dreamer_ref
from fullstep.golden import noise as noise_lib

RESULTS = pathlib.Path(__file__).resolve().parents[1] / 'results'


def cpu_name():
  try:
    for line in open('/proc/cpuinfo'):
      if line.startswith('model name'):
        return line.split(':', 1)[1].strip()
  except OSError:
    pass
  return platform.processor()


def time_policy(dtype, iters):
  import jax
  import jax.numpy as jnp
  ref = dreamer_ref.DreamerRef(dtype)
  params = {k: jnp.asarray(v) for k, v in ref.params.items()}
  obs = ref._obs_batch({k: np.zeros(s, np.float32) for k, s in dreamer_ref.OBS_SHAPES.items()}, False)
  nw = noise_lib.step_noise(noise_lib.XorShift64(1), ref.stoch, dreamer_ref.ACT_DIM)
  u = jnp.asarray(noise_lib.u16_to_float(nw['u16'])[None], jnp.float32)
  eps = jnp.asarray(noise_lib.gauss_exact(nw['g32'])[None], jnp.float32)
  carry = ref.initial()
  fz = ref._no_force()
  fn = ref._policy
  for _ in range(50):
    _, (carry, act, _) = fn(params, carry, obs, u, eps, fz, seed=ref._seed)
  jax.block_until_ready(act)
  ts = []
  for _ in range(iters):
    t = time.perf_counter()
    _, (carry, act, _) = fn(params, carry, obs, u, eps, fz, seed=ref._seed)
    jax.block_until_ready(act)
    ts.append(time.perf_counter() - t)
  ts = np.array(ts) * 1e6
  return dict(median_us=float(np.median(ts)), p10_us=float(np.percentile(ts, 10)),
              p90_us=float(np.percentile(ts, 90)))


def main():
  ap = argparse.ArgumentParser()
  ap.add_argument('--iters', type=int, default=2000)
  args = ap.parse_args()
  import jax
  res = dict(cpu=cpu_name(), cores=os.cpu_count(), jax=jax.__version__, batch=1,
             scope='full acting step (Agent.policy)', iters=args.iters,
             float32=time_policy('float32', args.iters), bfloat16=time_policy('bfloat16', args.iters))
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'baseline.json').write_text(json.dumps(res, indent=1))
  md = ['# CPU baseline: full acting step, batch 1', '',
        '<!-- Written by fullstep/eval/baseline.py. Do not edit. -->', '',
        f'{res["cpu"]}, {res["cores"]} logical cores, JAX {res["jax"]} (jit, device-resident inputs), '
        f'{args.iters} timed calls.', '',
        '| dtype | median us | p10 us | p90 us |', '|---|---|---|---|']
  for k in ('float32', 'bfloat16'):
    r = res[k]
    md.append(f'| {k} | {r["median_us"]:.1f} | {r["p10_us"]:.1f} | {r["p90_us"]:.1f} |')
  md.append('')
  (RESULTS / 'baseline.md').write_text('\n'.join(md))
  print('\n'.join(md))


if __name__ == '__main__':
  main()
