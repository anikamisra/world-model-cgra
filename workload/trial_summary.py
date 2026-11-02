"""Summarize the short training trials that pick the compute dtype (Step 2).

Usage (repo root): .venv/bin/python workload/trial_summary.py LABEL=LOGDIR [LABEL=LOGDIR ...]
Each LOGDIR is a short `workload/train.sh LOGDIR 6000 DTYPE --run.log_every 30` run, stopped
after a few log lines. The first log line (before training starts) is excluded; the median of
the remaining fps/policy (env steps/s) and fps/train (replayed steps/s) lines is reported.
Writes results/step2/train_trial.{json,md}.
"""
import json
import pathlib
import platform
import subprocess
import statistics
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]


def summarize(logdir):
  rows = [json.loads(l) for l in (pathlib.Path(logdir).expanduser() / 'metrics.jsonl').read_text().splitlines() if l]
  steady = rows[1:]
  pol = [r['fps/policy'] for r in steady if 'fps/policy' in r]
  trn = [r['fps/train'] for r in steady if 'fps/train' in r]
  return dict(log_lines=len(rows), steady_lines=len(steady), last_step=rows[-1]['step'],
              env_steps_per_s=round(statistics.median(pol), 2), replayed_steps_per_s=round(statistics.median(trn), 1))


def main():
  out = {}
  for arg in sys.argv[1:]:
    label, logdir = arg.split('=', 1)
    out[label] = summarize(logdir)
  best = max(out, key=lambda k: out[k]['env_steps_per_s'])
  machine = f'{platform.system()} {platform.machine()}'
  if platform.system() == 'Darwin':
    machine += ' ' + subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True,
                                    text=True).stdout.strip()
  result = dict(trials=out, faster=best, machine=machine,
                config='dmc_proprio (size1m, walker-walk, train_ratio 1024), JAX on CPU')
  d = REPO / 'results' / 'step2'
  d.mkdir(parents=True, exist_ok=True)
  (d / 'train_trial.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# Training trial (Step 2)', '', 'Machine-written by `workload/trial_summary.py`.', '',
        f"Machine: {result['machine']}. Config: {result['config']}.",
        'Median over steady-state log lines (first line excluded).', '',
        '| compute dtype | env steps/s | replayed steps/s | steady log lines |', '| --- | --- | --- | --- |']
  md += [f"| {k} | {v['env_steps_per_s']} | {v['replayed_steps_per_s']} | {v['steady_lines']} |" for k, v in out.items()]
  md += ['', f'Faster: **{best}**.', '']
  (d / 'train_trial.md').write_text('\n'.join(md))
  print('\n'.join(md))


if __name__ == '__main__':
  main()
