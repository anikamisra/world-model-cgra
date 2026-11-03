"""Training curve of the DreamerV3 run that produced the vectors (Step 2).

Usage (repo root): .venv/bin/python workload/train_curve.py LOGDIR
Reads LOGDIR/scores.jsonl (DreamerV3 writes one line per finished training episode with
'episode/score') and writes results/step2/train_curve.{csv,png,md}. These are returns of the
training episodes (the dmc_proprio config runs no separate evaluation episodes), labelled so.
"""
import csv
import json
import pathlib
import pickle
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
WINDOW = 10  # episodes in the moving average


def main():
  if len(sys.argv) != 2:
    print(__doc__, file=sys.stderr)
    return 2
  logdir = pathlib.Path(sys.argv[1]).expanduser()
  rows = [json.loads(l) for l in (logdir / 'scores.jsonl').read_text().splitlines() if l.strip()]
  rows = [(int(r['step']), float(r['episode/score'])) for r in rows if 'episode/score' in r]
  out = REPO / 'results' / 'step2'
  out.mkdir(parents=True, exist_ok=True)
  with open(out / 'train_curve.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['env_step', 'training_episode_return'])
    w.writerows(rows)
  import matplotlib
  matplotlib.use('Agg')
  import matplotlib.pyplot as plt
  steps = np.array([s for s, _ in rows])
  score = np.array([v for _, v in rows])
  fig, ax = plt.subplots(figsize=(6, 3.5), dpi=150)
  ax.plot(steps, score, '.', ms=2, alpha=0.35, color='#4C72B0', label='training episode')
  if len(score) >= WINDOW:
    avg = np.convolve(score, np.ones(WINDOW) / WINDOW, mode='valid')
    ax.plot(steps[WINDOW - 1:], avg, color='#4C72B0', lw=1.5, label=f'mean of last {WINDOW}')
  ax.set_xlabel('environment steps')
  ax.set_ylabel('training episode return')
  ax.set_title('DreamerV3 dmc_proprio (size1m), walker-walk, seed 0')
  ax.grid(alpha=0.3)
  ax.legend(loc='lower right', frameon=False)
  fig.tight_layout()
  fig.savefig(out / 'train_curve.png')
  ckpt = (logdir / 'ckpt' / (logdir / 'ckpt' / 'latest').read_text().strip() / 'step.pkl')
  ckpt_step = int(pickle.loads(ckpt.read_bytes()))
  md = ['# Training curve (Step 2)', '',
        'Machine-written by `workload/train_curve.py` from the run\'s `scores.jsonl`. Returns of training '
        'episodes (dmc_proprio runs no separate evaluation episodes); plot: `train_curve.png`, data: `train_curve.csv`.', '',
        '| Quantity | Value |', '| --- | --- |',
        f'| Training episodes | {len(rows)} |',
        f'| Last logged env step | {int(steps[-1]) if len(steps) else 0} |',
        f'| Checkpoint env step (vectors and params come from it) | {ckpt_step} |',
        f'| Mean return, first {WINDOW} episodes | {score[:WINDOW].mean():.1f} |',
        f'| Mean return, last {WINDOW} episodes | {score[-WINDOW:].mean():.1f} |',
        f'| Max return | {score.max():.1f} |', '']
  (out / 'train_curve.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
