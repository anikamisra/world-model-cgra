"""Write RTL test vectors (hex) from a vector .npz (spec §3.3).

For each requested block k, OUT/block<k>/ gets:
  W.hex        3B*B words, row-major: line i*3B + j = W_k[i][j]              (Q2.13)
  b.hex        3B words, reset | candidate | update, -1 folded into update   (Q2.13)
  h0.hex       B words, h before the first step                              (Q0.15)
  x.hex        T*B words, step-major: line t*B + i = x_t[i]                  (Q4.11)
  h_expect.hex T*B words, step-major: line t*B + i = h after step t          (Q0.15)
and OUT/tanh_table.hex holds the shared table (128 bases, then 128 slopes).
Each line is one 16-bit two's-complement word as 4 hex digits ($readmemh format).

Expected values come from the fixed-point golden model run as a closed loop (spec §3.2):
real-data files ('imagine', 'observe') need the `_core` parameters for the host model;
'directed' files carry their own x and need none. A vector whose accumulators leave the range
the hardware computes exactly is refused (golden.fixed.check_hw_acc_range).

Usage: python -m golden.npz2hex VECTOR.npz OUT_DIR [--params CORE.npz] [--blocks 0 1 ...]
"""
import argparse
import json
import pathlib

import numpy as np

from golden import fixed
from golden import params as P
from golden import tanh_table


def write_words(path, words):
  """One 16-bit two's-complement word per line, 4 lowercase hex digits."""
  w = np.asarray(words, np.int64).ravel()
  assert w.min(initial=0) >= -(1 << 15) and w.max(initial=0) < (1 << 15), 'word out of 16-bit range'
  pathlib.Path(path).write_text(''.join(f'{int(v) & 0xFFFF:04x}\n' for v in w))


def read_words(path):
  """Inverse of write_words: signed int64 array."""
  w = np.array([int(line, 16) for line in pathlib.Path(path).read_text().split()], np.int64)
  return np.where(w >= (1 << 15), w - (1 << 16), w)


def load_core_params(path):
  with np.load(path) as f:
    return {k: f[k] for k in f.files}


def is_directed(npz_path, data):
  return pathlib.Path(npz_path).parent.name == 'directed' or 'stoch' not in data


def expected(npz_path, core_params=None):
  """Run the closed-loop fixed-point golden model for one vector file.

  Returns dict(Wq [BLOCKS,B,3B], bq [BLOCKS,3B], h0q [BLOCKS,B], xq [T,BLOCKS,B], h [T,BLOCKS,B]).
  """
  with np.load(npz_path) as f:
    data = {k: f[k] for k in f.files}
  Wq = np.stack([fixed.q_w(data['W'][k]) for k in range(P.BLOCKS)])
  bq = np.stack([fixed.q_w(fixed.fold_bias(data['b'][k])) for k in range(P.BLOCKS)])
  if is_directed(npz_path, data):
    out = fixed.rollout_fx(data['h_in'][0], None, None, Wq, bq, None, x_given=data['x'])
  else:
    if core_params is None:
      raise ValueError(f'{npz_path}: real-data vectors need --params (the _core parameters)')
    out = fixed.rollout_fx(data['h_in'][0], data['stoch'], data['action'], Wq, bq, core_params)
  fixed.check_hw_acc_range(out['xq'], Wq, bq, str(npz_path))
  return dict(Wq=Wq, bq=bq, **out)


def write_test(npz_path, out_dir, core_params=None, blocks=None):
  out_dir = pathlib.Path(out_dir)
  out_dir.mkdir(parents=True, exist_ok=True)
  write_words(out_dir / 'tanh_table.hex', tanh_table.words())
  e = expected(npz_path, core_params)
  blocks = range(P.BLOCKS) if blocks is None else blocks
  for k in blocks:
    d = out_dir / f'block{k}'
    d.mkdir(exist_ok=True)
    write_words(d / 'W.hex', e['Wq'][k].reshape(-1))    # i*3B + j
    write_words(d / 'b.hex', e['bq'][k])
    write_words(d / 'h0.hex', e['h0q'][k])
    write_words(d / 'x.hex', e['xq'][:, k].reshape(-1))  # t*B + i
    write_words(d / 'h_expect.hex', e['h'][:, k].reshape(-1))
  meta = {'source': str(npz_path), 'steps': int(e['xq'].shape[0]), 'blocks': list(blocks)}
  (out_dir / 'meta.json').write_text(json.dumps(meta, indent=2) + '\n')
  return e


def main():
  ap = argparse.ArgumentParser(description='Write RTL hex vectors from a vector .npz.')
  ap.add_argument('npz')
  ap.add_argument('out_dir')
  ap.add_argument('--params', help='_core parameters .npz (needed for imagine/observe files)')
  ap.add_argument('--blocks', type=int, nargs='*', help='blocks to write (default: all)')
  args = ap.parse_args()
  core = load_core_params(args.params) if args.params else None
  write_test(args.npz, args.out_dir, core, args.blocks)


if __name__ == '__main__':
  main()
