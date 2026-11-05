"""Summarize the short training trials that pick the compute dtype (Step 2).

Usage (repo root): .venv/bin/python workload/trial_summary.py LABEL=LOGDIR [LABEL=LOGDIR ...]
Each LOGDIR is a short `workload/train.sh LOGDIR 20000 DTYPE PLATFORM --run.log_every 30` run,
stopped after a few log lines. The first log line (before training starts) is excluded; the median of
the remaining fps/policy (env steps/s) and fps/train (replayed steps/s) lines is reported.
Writes results/step2/train_trial.{json,md}.
"""
import json
import os
import pathlib
import platform
import re
import statistics
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]


def summarize(logdir):
  rows = [json.loads(l) for l in (pathlib.Path(logdir).expanduser() / 'metrics.jsonl').read_text().splitlines() if l]
  steady = rows[1:]
  pol = [r['fps/policy'] for r in steady if 'fps/policy' in r]
  trn = [r['fps/train'] for r in steady if 'fps/train' in r]
  cfg = (pathlib.Path(logdir).expanduser() / 'config.yaml').read_text()
  platform_ = re.search(r'^  platform: (\w+)', cfg, re.M).group(1)
  dtype = re.search(r'^  compute_dtype: (\w+)', cfg, re.M).group(1)
  return dict(platform=platform_, compute_dtype=dtype, log_lines=len(rows), steady_lines=len(pol),
              last_step=rows[-1]['step'], env_steps_per_s=round(statistics.median(pol), 2),
              replayed_steps_per_s=round(statistics.median(trn), 1))


def machine():
  """CPU model (and GPU model, if an NVIDIA GPU is visible) of this machine."""
  m = f'{platform.system()} {platform.machine()}'
  if platform.system() == 'Darwin':
    return m + ' ' + subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True,
                                    text=True).stdout.strip()
  cpu = next((l.split(':', 1)[1].strip() for l in open('/proc/cpuinfo') if l.startswith('model name')), '?')
  m += f', {cpu}, {len(os.sched_getaffinity(0))} CPUs available'
  try:
    gpu = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], capture_output=True,
                         text=True, timeout=30).stdout.strip().splitlines()
    if gpu:
      m += f', GPU {gpu[0]}'
  except (OSError, subprocess.SubprocessError):
    pass
  return m


def main():
  out = {}
  for arg in sys.argv[1:]:
    label, logdir = arg.split('=', 1)
    out[label] = summarize(logdir)
  best = max(out, key=lambda k: out[k]['env_steps_per_s'])
  result = dict(trials=out, faster=best, machine=machine(),
                config='dmc_proprio (size1m, walker-walk, train_ratio 1024)')
  d = REPO / 'results' / 'step2'
  d.mkdir(parents=True, exist_ok=True)
  (d / 'train_trial.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Training trial (Step 2)', '', 'Machine-written by `workload/trial_summary.py`.', '',
        f"Machine: {result['machine']}. Config: {result['config']}.",
        'Median over the steady-state log lines with throughput (the first one, before training starts, is excluded).', '',
        '| trial | JAX platform | compute dtype | env steps/s | replayed steps/s | log lines used |',
        '| --- | --- | --- | --- | --- | --- |']
  md += [f"| {k} | {v['platform']} | {v['compute_dtype']} | {v['env_steps_per_s']} | {v['replayed_steps_per_s']} "
         f"| {v['steady_lines']} |" for k, v in out.items()]
  md += ['', f'Faster: **{best}**.', '']
  (d / 'train_trial.md').write_text('\n'.join(md))
  print('\n'.join(md))


if __name__ == '__main__':
  main()
