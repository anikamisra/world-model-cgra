"""Bit- and schedule-accurate model of the weight-stationary GRU block (fullstep/rtl/ws_gru_block.sv).

Reference for the RTL: the same host address decode, bank layout, issue order, 32-bit wrapping
accumulators, drain, and the gating unit decomposed into the RTL's pipeline operations. It is checked
against main's golden.fixed.kernel_fx (the normative fixed-point model) on main's committed vectors.

Organization (fullstep/docs/04_ws_block.md):
  LANES = 16 PEs (a 4x4 grid), each with a private weight bank of 4 groups x 195 words.
  Output j of gate g (column g*B + j) lives in lane j % 16, group q = j // 16.
  Bank word q*195 + 3*k + g holds the bias b[g*B + j] (k = 0) or W[k-1][g*B + j] (k = 1..64).
  Every cycle all banks read the same word c = 0..779 (q, k, g with g fastest); x[k-1] (or 2048 = 1.0 in
  Q4.11 for the bias row) is broadcast; lane l accumulates into its accumulator g. After the last word
  of a group the three accumulators of all 16 lanes are latched into a drain chain that feeds the gating
  unit one output per cycle while the next group runs.

Usage: python -m fullstep.eval.ws_model [--blocks 0 ...]   (checks every committed vector file)
"""
import argparse
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from golden import fixed  # noqa: E402
from golden import npz2hex  # noqa: E402
from golden import params as P  # noqa: E402
from golden import tanh_table  # noqa: E402

B = P.B
LANES = 16
GROUPS = B // LANES                 # 4
ROWS = B + 1                        # bias row + B weight rows
GROUP_WORDS = 3 * ROWS              # 195
BANK_WORDS = GROUPS * GROUP_WORDS   # 780
X_ONE = 1 << P.X_FRAC               # bias row input: 1.0 in Q4.11, so b * X_ONE = b << BIAS_SHIFT
assert P.BIAS_SHIFT == P.X_FRAC
PE_LATENCY = 6                      # issue -> lane 0 in the gating unit (bank read, w/x regs, product halves,
                                    # product, accumulate, drain load)
GATE_LATENCY = 17                   # gating unit: G0 -> h written at the end of G16
BASE, SLOPE = tanh_table.table()


def wrap32(v):
  v = np.asarray(v, np.int64) & 0xFFFFFFFF
  return np.where(v >= 1 << 31, v - (1 << 32), v)


def host_decode(a):
  """Host word address -> (region, lane, bank offset or index). Region: W, b, x, h, tanh, none."""
  if a < P.ADDR_B:
    n3, j = a >> 6, a & (B - 1)          # a = i*3B + g*B + j, so a >> 6 = 3i + g (B = 64)
    return 'W', j % LANES, (j // LANES) * GROUP_WORDS + 3 + n3
  if a < P.ADDR_X:
    col = a - P.ADDR_B
    g, j = col >> 6, col & (B - 1)
    return 'b', j % LANES, (j // LANES) * GROUP_WORDS + g
  if a < P.ADDR_H:
    return 'x', None, a - P.ADDR_X
  if a < P.ADDR_TANH:
    return 'h', None, a - P.ADDR_H
  if a < P.ADDR_WORDS:
    return 'tanh', None, a - P.ADDR_TANH
  return 'none', None, None


def load_banks(Wq, bq):
  """Host writes of W (row-major i*3B + col) and b, through host_decode, into 16 banks."""
  banks = np.zeros((LANES, BANK_WORDS), np.int64)
  for a, v in enumerate(np.asarray(Wq).ravel()):
    _, lane, off = host_decode(P.ADDR_W + a)
    banks[lane, off] = v
  for a, v in enumerate(np.asarray(bq).ravel()):
    _, lane, off = host_decode(P.ADDR_B + a)
    banks[lane, off] = v
  return banks


def mac_phase(banks, xq):
  """The issue loop: returns drains [GROUPS, LANES, 3] (int32 accumulators) as latched per group."""
  acc = np.zeros((LANES, 3), np.int64)
  drains = np.zeros((GROUPS, LANES, 3), np.int64)
  for c in range(BANK_WORDS):
    q, rem = divmod(c, GROUP_WORDS)
    k, g = divmod(rem, 3)
    xv = X_ONE if k == 0 else int(xq[k - 1])
    xv_hi, xv_lo = xv >> 8, xv & 255             # the PE's two 16x8 halves (signed high byte)
    prod = banks[:, c] * xv_hi * 256 + banks[:, c] * xv_lo
    acc[:, g] = wrap32(prod if k == 0 else acc[:, g] + prod)
    if k == ROWS - 1 and g == 2:
      drains[q] = acc
  return drains


# ---- gating unit, as the RTL's stages

def rnd(v, k):
  return (np.asarray(v, np.int64) + (1 << (k - 1))) >> k


def sat16(v):
  return np.clip(np.asarray(v, np.int64), -(1 << 15), (1 << 15) - 1)


def pwl(x):
  """ws_pwl: P0 |x|; P1 ROM lookup; P2 base + rnd(slope*off, 11); P3 saturate, sign."""
  x = np.asarray(x, np.int64)
  a, neg = np.abs(x), x < 0
  idx, off = a >> 7, a & 127
  satf = idx >= 128
  base, slope = BASE[idx & 127], SLOPE[idx & 127]
  mag = base + rnd(slope * off, P.TANH_SLOPE_SHIFT)
  m = np.where(satf, P.TANH_MAX, np.minimum(mag, P.TANH_MAX))
  return np.where(neg, -m, m)


def gate(acc_r, acc_c, acc_u, h):
  pre_r, pre_c, pre_u = (sat16(rnd(a, P.ACC2PRE_SHIFT)) for a in (acc_r, acc_c, acc_u))   # G0
  t_r, t_u = rnd(pre_r, 1), rnd(pre_u, 1)                                                # G1
  y_r, y_u = pwl(t_r), pwl(t_u)                                                          # G1-G4
  r, u = sat16(rnd(y_r, 1) + P.SIGMOID_HALF), sat16(rnd(y_u, 1) + P.SIGMOID_HALF)        # G5
  prc = r * (pre_c >> 8) * 256 + r * (pre_c & 255)                                       # G6 halves, G7 sum
  rc = sat16(rnd(prc, P.RC_SHIFT))                                                       # G7
  c = pwl(rc)                                                                            # G8-G11
  d = c - h                                                                              # G12
  p = u * (d >> 8) * 256 + u * (d & 255)                                                 # G13 halves, G14 sum
  return sat16(h + rnd(p, P.BLEND_SHIFT))                                                # G15


def step(banks, xq, hq):
  drains = mac_phase(banks, xq)
  h = np.asarray(hq, np.int64).copy()
  for q in range(GROUPS):
    j = q * LANES + np.arange(LANES)
    h[j] = gate(drains[q, :, 0], drains[q, :, 1], drains[q, :, 2], h[j])
  return h


def cycles():
  """Start-to-done cycles of the RTL schedule (edges counted from the one that accepts start).

  Words are issued in cycles 1..780; lane 0 of a group's drain enters the gating unit PE_LATENCY cycles
  after the group's last word, the 16 lanes follow one per cycle, and each output's h write lands at the
  end of its G15. done rises at the edge of the last write.
  """
  last_issue = BANK_WORDS
  last_output_g0 = last_issue + PE_LATENCY + LANES - 1
  return last_output_g0 + GATE_LATENCY - 1


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--blocks', type=int, nargs='*', default=list(range(P.BLOCKS)))
  args = ap.parse_args()
  core = npz2hex.load_core_params(REPO / 'params' / 'size1m_core_params.npz')
  files = [f for s in ('directed', 'imagine', 'observe') for f in sorted((REPO / 'vectors' / 'size1m' / s).glob('*.npz'))]
  steps = mism = 0
  for f in files:
    e = npz2hex.expected(f, None if f.parent.name == 'directed' else core)
    for k in args.blocks:
      banks = load_banks(e['Wq'][k], e['bq'][k])
      h = e['h0q'][k]
      for t in range(e['xq'].shape[0]):
        h = step(banks, e['xq'][t, k], h)
        ref = fixed.kernel_fx(e['xq'][t, k], (e['h'][t - 1, k] if t else e['h0q'][k]), e['Wq'][k], e['bq'][k])
        mism += int(np.sum(h != e['h'][t, k])) + int(np.sum(h != ref))
        steps += 1
  print(f'ws_model: {len(files)} files, blocks {args.blocks}, {steps} block steps, mismatches vs golden: {mism}')
  print(f'ws_model: predicted start-to-done cycles: {cycles()}')
  return 0 if mism == 0 else 1


if __name__ == '__main__':
  sys.exit(main())
