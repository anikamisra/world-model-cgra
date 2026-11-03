"""Synthesize the directed test vectors (spec §3.3, Step 2): crafted W, b, x and h, no host model.

Usage (repo root): .venv/bin/python workload/directed_vectors.py [--out vectors/size1m/directed] [--seed 0]

Each case is a .npz with the §3.3 arrays x, h_in, h_out, pre [T, BLOCKS, ...], W [BLOCKS, B, 3B]
and b [BLOCKS, 3B] (checkpoint convention: no -1 in b). There is no stoch/action: directed files
need no host model. All crafted W, b, x and h values are exact multiples of their Q-format LSB, so
quantization is exact. h_out and pre come from the float32 reference run as a closed loop on the
given x (h_in[t+1] = h_out[t]). Every case keeps the accumulator inside Q7.24 (|partial sum| < 128).

Cases:
  sat_pos, sat_neg  pre-activations of all gates saturate at +16 / -16
  update_near_0     pre_u = -16: u ~ 0, h ~ h_old
  update_near_1     pre_u = +16: u ~ 1, h ~ c
  zero_h            h = 0, realistic random W, x
  extremes          extreme representable x (+-16), W, b (+-4) and h (-1, 1 - 2^-15)
  x_minus16         x = -16 exactly in every element
  random_walk       15 steps of realistic random x with h fed back
"""
import argparse
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from golden import fixed, float_ref  # noqa: E402
from golden import params as P  # noqa: E402

B, G = P.B, P.BLOCKS
X_LSB, W_LSB, H_LSB = 2.0 ** -P.X_FRAC, 2.0 ** -P.W_FRAC, 2.0 ** -P.H_FRAC
X_MAX, W_MAX, H_MAX = 16 - X_LSB, 4 - W_LSB, 1 - H_LSB


def snap(v, lsb):
  """Round to the nearest multiple of lsb (float32-exact for these formats)."""
  return (np.round(np.asarray(v, np.float64) / lsb) * lsb).astype(np.float32)


def unfold(b_folded):
  """Bias as a checkpoint would store it: the -1 is removed again from the update gate."""
  b = np.asarray(b_folded, np.float64).copy()
  b[..., 2 * B:] -= P.UPDATE_BIAS_OFFSET
  return b.astype(np.float32)


def finish(x, h0, W, b):
  """Run the float closed loop and assemble the §3.3 arrays."""
  T = len(x)
  h_in, h_out, pre = [], [], []
  h = h0.astype(np.float32)
  for t in range(T):
    outs = [float_ref.gru_block_step(x[t, k], h[k], W[k], b[k], return_preacts=True) for k in range(G)]
    h_in.append(h)
    h = np.stack([o[0] for o in outs])
    h_out.append(h)
    pre.append(np.stack([o[1] for o in outs]))
  arrays = dict(x=x.astype(np.float32), h_in=np.stack(h_in), h_out=np.stack(h_out),
                pre=np.stack(pre), W=W.astype(np.float32), b=b.astype(np.float32))
  # Accumulator range check (spec §3.1): every partial sum below 128 in magnitude.
  Wq = np.stack([fixed.q_w(W[k]) for k in range(G)])
  bq = np.stack([fixed.q_w(fixed.fold_bias(b[k])) for k in range(G)])
  for t in range(T):
    for k in range(G):
      _, peak = fixed.accumulate(fixed.q_x(x[t, k]), Wq[k], bq[k])
      assert peak < 128 << P.ACC_FRAC, f'accumulator out of Q7.24 range ({peak / 2 ** 24:.1f})'
  return arrays


def realistic(rng, T=1):
  x = snap(np.maximum(rng.normal(0, 1, (T, G, B)), -0.27) * 1.5, X_LSB)
  W = snap(rng.normal(0, 0.15, (G, B, 3 * B)), W_LSB)
  b = snap(rng.normal(0, 0.5, (G, 3 * B)), W_LSB)
  h0 = snap(rng.uniform(-0.95, 0.95, (G, B)), H_LSB)
  return x, h0, W, b


def gate_block(value_per_gate):
  """W with every input row equal to `value_per_gate` for its gate's columns."""
  W = np.zeros((B, 3 * B), np.float32)
  for g, v in enumerate(value_per_gate):
    W[:, g * B:(g + 1) * B] = v
  return W


def cases(seed):
  rng = np.random.default_rng(seed)
  out = {}

  # All gates saturated. x = 1, W = 1 (per gate) -> partial sums up to 64 (< 128); pre = 64 -> +16.
  for name, sign in (('sat_pos', 1.0), ('sat_neg', -1.0)):
    x = np.ones((1, G, B), np.float32)
    W = np.stack([gate_block([sign] * 3) for _ in range(G)])
    b = np.zeros((G, 3 * B), np.float32)
    h0 = snap(rng.uniform(-1, H_MAX, (G, B)), H_LSB)
    out[name] = finish(x, h0, W, b)

  # Update gate pinned near 0 or 1 by its pre-activation; reset/candidate realistic.
  for name, sign in (('update_near_0', -1.0), ('update_near_1', 1.0)):
    x, h0, W, b = realistic(rng)
    x = np.abs(x) + 0.5  # positive inputs so the update columns add up
    x = snap(np.minimum(x, 1.0), X_LSB)
    W[:, :, 2 * B:] = sign * 0.5
    out[name] = finish(x, h0, W, b)

  x, _, W, b = realistic(rng)
  out['zero_h'] = finish(x, np.zeros((G, B), np.float32), W, b)

  # Extremes: x alternates +16 (max) and -16; one nonzero W row per column, alternating +-4.
  x = np.where(np.arange(B) % 2 == 0, X_MAX, -16.0).astype(np.float32)
  x = np.broadcast_to(x, (1, G, B)).copy()
  W = np.zeros((G, B, 3 * B), np.float32)
  for k in range(G):
    for j in range(3 * B):
      W[k, (j + k) % B, j] = W_MAX if (j + k) % 3 else -4.0
  b_folded = np.where(np.arange(3 * B) % 2 == 0, W_MAX, -4.0).astype(np.float32)
  b = np.broadcast_to(unfold(b_folded), (G, 3 * B)).copy()
  h0 = np.where(np.arange(B) % 2 == 0, -1.0, H_MAX).astype(np.float32)
  out['extremes'] = finish(x, np.broadcast_to(h0, (G, B)).copy(), W, b)

  # x = -16 exactly everywhere, small weights so the accumulator stays in range.
  x = np.full((1, G, B), -16.0, np.float32)
  _, h0, W, b = realistic(rng)
  W = snap(W * 0.25, W_LSB)
  out['x_minus16'] = finish(x, h0, W, b)

  x, h0, W, b = realistic(rng, T=15)
  out['random_walk'] = finish(x, h0, W, b)
  return out


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--out', default=str(REPO / 'vectors' / P.PRESET / 'directed'))
  ap.add_argument('--seed', type=int, default=0)
  args = ap.parse_args()
  out = pathlib.Path(args.out)
  out.mkdir(parents=True, exist_ok=True)
  for name, arrays in cases(args.seed).items():
    meta = dict(preset=np.array(P.PRESET), source=np.array('directed'), case=np.array(name),
                seed=np.array(args.seed), commit=np.array(''), task=np.array(''),
                checkpoint_sha256=np.array(''))
    path = out / f'{args.seed}_{name}.npz'
    np.savez_compressed(path, **arrays, **meta)
    print('wrote', path.relative_to(REPO), {k: v.shape for k, v in arrays.items()})


if __name__ == '__main__':
  main()
