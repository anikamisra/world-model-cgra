"""Baseline timing of the GRU step on general-purpose hardware (spec §6 Step 2).

Usage (repo root): .venv/bin/python workload/baseline_timing.py [--runs 200] [--out-dir results/step2]
Writes OUT_DIR/baseline.{json,md}. Numbers are reported, not asserted (make verify-step2 runs
this script into a temporary directory, so the committed numbers stay those of the recorded run).

What is timed (JAX jit, float32 compute, matmul precision 'highest', i.e. no TF32 on the GPU):
  block  one GRU block step, spec §2: g = x_k W_k + b_k; r, c, u gates; h_k blend
         (x_k, h_k [N, B]; W_k [B, 3B]; b_k [3B]; block 0 of the trained parameters)
  core   DreamerV3's own RSSM._core (third_party/dreamerv3 @ e01491f) through ninjax: the host
         part (dynin0/1/2, dynhid0) plus all 8 blocks (deter [N, 512], stoch, action)
at batch N = 1 and 1,024 (1,024 = the imagination batch, 16 x 64 replayed starts), on every
available JAX platform: the host CPU and, if present, an NVIDIA GPU (CUDA; needs the jax[cuda12] plugin). This replaces the
Apple M5 CPU / MPS baseline of the original spec (change log, §10).

Parameters come from params/size1m_core_params.npz (trained checkpoint); inputs are random with a
fixed seed. Each case is compiled, run 20 times to warm up, then timed --runs times, each call
ending with block_until_ready; the median and the 10th/90th percentiles are reported in µs.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import platform
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
BATCHES = (1, 1024)
WARMUP = 20


def gpu_name():
  try:
    out = subprocess.run(['nvidia-smi', '--query-gpu=name,driver_version', '--format=csv,noheader'],
                         capture_output=True, text=True, timeout=30)
    return out.stdout.strip().splitlines()[0] if out.returncode == 0 and out.stdout.strip() else None
  except (OSError, subprocess.SubprocessError):
    return None


def cpu_name():
  if platform.system() == 'Darwin':
    return subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True,
                          text=True).stdout.strip()
  return next((l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')), '?')


def time_fn(fn, args, runs):
  import numpy as np
  for _ in range(WARMUP):
    _block(fn(*args))
  ts = []
  for _ in range(runs):
    t0 = time.perf_counter_ns()
    _block(fn(*args))
    ts.append((time.perf_counter_ns() - t0) / 1e3)
  ts = np.asarray(ts)
  return dict(median_us=float(np.median(ts)), p10_us=float(np.percentile(ts, 10)),
              p90_us=float(np.percentile(ts, 90)), runs=runs)


def _block(out):
  import jax
  jax.tree_util.tree_map(lambda a: a.block_until_ready(), out)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--runs', type=int, default=200)
  ap.add_argument('--out-dir', default=str(REPO / 'results' / 'step2'))
  args = ap.parse_args()
  assert args.runs >= 100, 'the spec asks for the median of at least 100 runs'

  # A GPU is timed only if JAX can use it: nvidia-smi alone is not enough (a host venv without the
  # jax[cuda12] plugin, make setup-python without WMCGRA_CUDA=1, would fail on JAX_PLATFORMS=cuda).
  gpu = gpu_name() if importlib.util.find_spec('jax_cuda12_plugin') else None
  os.environ['JAX_PLATFORMS'] = 'cpu,cuda' if gpu else 'cpu'  # before golden.dreamer_ref sets cpu
  import jax
  import jax.numpy as jnp
  import numpy as np
  import vectorlib
  from golden import dreamer_ref
  from golden import host
  from golden import params as P
  jax.config.update('jax_default_matmul_precision', 'highest')

  core_p, meta = vectorlib.core_params()
  W0, b0 = host.dyngru_block(core_p, 0)
  B = P.B

  def block_step(x, h, W, b):
    g = x @ W + b
    r = jax.nn.sigmoid(g[..., :B])
    c = jnp.tanh(r * g[..., B:2 * B])
    u = jax.nn.sigmoid(g[..., 2 * B:] - 1.0)
    return u * c + (1.0 - u) * h

  core, nj = dreamer_ref.make_core()
  rng = np.random.default_rng(0)
  stoch_n, classes = dreamer_ref.SIZE1M_RSSM['stoch'], dreamer_ref.SIZE1M_RSSM['classes']
  init_args = (np.zeros((1, P.DETER), np.float32), np.zeros((1, stoch_n, classes), np.float32),
               np.zeros((1, dreamer_ref.WALKER_ACTION_DIM), np.float32))
  names = sorted(nj.init(core)({}, *init_args, seed=0))
  core_params = {n: np.asarray(core_p[n.split('/', 1)[1]], np.float32) for n in names}
  core_fn = jax.jit(nj.pure(core))

  devices = [('cpu', jax.devices('cpu')[0])]
  if gpu:
    devices.append(('cuda', jax.devices('cuda')[0]))
  rows = []
  for plat, dev in devices:
    put = lambda a: jax.device_put(np.asarray(a), dev)
    blk = jax.jit(block_step)
    pdev = {k: put(v) for k, v in core_params.items()}
    for n in BATCHES:
      x = rng.standard_normal((n, B)).astype(np.float32)
      h = rng.uniform(-1, 1, (n, B)).astype(np.float32)
      r = time_fn(blk, (put(x), put(h), put(W0), put(b0)), args.runs)
      rows.append(dict(platform=plat, kernel='block', batch=n, **r))
      deter = rng.uniform(-1, 1, (n, P.DETER)).astype(np.float32)
      stoch = np.eye(classes, dtype=np.float32)[rng.integers(0, classes, (n, stoch_n))]
      action = rng.uniform(-1, 1, (n, dreamer_ref.WALKER_ACTION_DIM)).astype(np.float32)
      fn = lambda p, d, s, a: core_fn(p, d, s, a)[1]
      r = time_fn(fn, (pdev, put(deter), put(stoch), put(action)), args.runs)
      rows.append(dict(platform=plat, kernel='core', batch=n, **r))
      print(rows[-2], rows[-1], flush=True)

  labels = {'cpu': f'CPU: {cpu_name()} ({len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()} CPUs available), JAX jit',
            'cuda': f'GPU: {gpu} (CUDA), JAX jit'}
  result = dict(machine=f'{platform.system()} {platform.machine()}', platforms={p: labels[p] for p, _ in devices},
                jax=jax.__version__, dtype='float32', matmul_precision='highest', warmup=WARMUP,
                checkpoint_sha256=str(meta['checkpoint_sha256']), rows=rows)
  out = pathlib.Path(args.out_dir)
  out.mkdir(parents=True, exist_ok=True)
  (out / 'baseline.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Baseline timing (Step 2)', '', 'Machine-written by `workload/baseline_timing.py`. '
        f"JAX {result['jax']}, float32, matmul precision `highest`. Median of {args.runs} timed calls "
        f'after {WARMUP} warm-up calls; each call ends with `block_until_ready`.', '']
  md += [f'- **{p}**: {labels[p]}' for p, _ in devices]
  md += ['', '`block` = one GRU block step (one of 8 per sequence-model step); `core` = DreamerV3\'s '
         'full `RSSM._core` (host part + 8 blocks).', '',
         '| Platform | Kernel | Batch | Median µs per call | p10-p90 µs | µs per sample |',
         '| --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['platform']} | {r['kernel']} | {r['batch']} | {r['median_us']:.1f} | "
              f"{r['p10_us']:.1f}-{r['p90_us']:.1f} | {r['median_us'] / r['batch']:.3f} |")
  md.append('')
  (out / 'baseline.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
