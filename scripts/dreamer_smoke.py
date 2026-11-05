"""Step 0 DreamerV3 smoke run: prove the pinned DreamerV3 trains on this machine's CPU.

Usage (from the repo root): .venv/bin/python scripts/dreamer_smoke.py
Runs workload/run_dreamer.py with
  --configs dmc_proprio debug --jax.platform cpu --jax.compute_dtype float32 --run.steps 20000
in a fresh logdir under $WMCGRA_ARTIFACTS/smoke/, then checks: exit code 0, wall time under
600 s, a checkpoint was saved, and metrics.jsonl holds training losses and episode scores.
Writes results/step0/dreamer_smoke.{json,md}. Exit code 0 only if every check passes.
"""
import json
import os
import pathlib
import platform
import shutil
import subprocess
import sys
import time

REPO = pathlib.Path(__file__).resolve().parents[1]
ARTIFACTS = pathlib.Path(os.environ.get('WMCGRA_ARTIFACTS', pathlib.Path.home() / 'world-model-cgra-artifacts'))
LIMIT_S = 600
STEPS = 20000
FLAGS = ['--configs', 'dmc_proprio', 'debug', '--jax.platform', 'cpu',
         '--jax.compute_dtype', 'float32', '--run.steps', str(STEPS)]


def main():
  logdir = ARTIFACTS / 'smoke' / 'dreamer_step0'
  if logdir.exists():
    shutil.rmtree(logdir)
  logdir.parent.mkdir(parents=True, exist_ok=True)
  log = ARTIFACTS / 'logs' / 'dreamer_smoke.log'
  log.parent.mkdir(parents=True, exist_ok=True)
  cmd = [sys.executable, str(REPO / 'workload' / 'run_dreamer.py'), '--logdir', str(logdir), *FLAGS]
  start = time.monotonic()
  with open(log, 'w') as f:
    try:
      code = subprocess.run(cmd, cwd=REPO, stdout=f, stderr=subprocess.STDOUT, timeout=LIMIT_S).returncode
    except subprocess.TimeoutExpired:
      code = 'timeout'
  elapsed = time.monotonic() - start

  rows = []
  metrics = logdir / 'metrics.jsonl'
  if metrics.is_file():
    rows = [json.loads(line) for line in metrics.read_text().splitlines() if line.strip()]
  keys = set().union(*rows) if rows else set()
  ckpt = (logdir / 'ckpt' / 'latest').is_file()
  scores = [r['episode/score'] for r in rows if 'episode/score' in r]
  checks = {
      'exit_code_0': code == 0,
      'under_600_s': elapsed < LIMIT_S,
      'checkpoint_saved': ckpt,
      'train_losses_logged': any(k.startswith('train/loss/') for k in keys),
      'episode_scores_logged': bool(scores),
  }
  result = {
      'command': 'workload/run_dreamer.py ' + ' '.join(FLAGS),
      'platform': f'{platform.system()} {platform.machine()}',
      'exit_code': code,
      'elapsed_s': round(elapsed, 1),
      'max_logged_step': max((r['step'] for r in rows), default=None),
      'metric_rows': len(rows),
      'episodes_logged': len(scores),
      'train_loss_keys': sorted(k for k in keys if k.startswith('train/loss/')),
      'checks': checks,
      'pass': all(checks.values()),
  }
  out = REPO / 'results' / 'step0'
  out.mkdir(parents=True, exist_ok=True)
  (out / 'dreamer_smoke.json').write_text(json.dumps(result, indent=2) + '\n')
  md = ['# DreamerV3 smoke run (Step 0)', '',
        'Machine-written by `scripts/dreamer_smoke.py`.', '',
        f"Command: `{result['command']}` (logdir under `$WMCGRA_ARTIFACTS/smoke/`).", '',
        '| Quantity | Value |', '| --- | --- |',
        f"| Platform | {result['platform']} |", f"| Exit code | {code} |",
        f"| Wall time (s) | {result['elapsed_s']} |", f"| Max logged step | {result['max_logged_step']} |",
        f"| Metric rows | {len(rows)} |", f"| Episodes logged | {len(scores)} |", '',
        '| Check | Result |', '| --- | --- |'] + \
       [f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in checks.items()] + \
       ['', f"**Overall: {'PASS' if result['pass'] else 'FAIL'}**", '']
  (out / 'dreamer_smoke.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if result['pass'] else 1


if __name__ == '__main__':
  sys.exit(main())
