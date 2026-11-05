"""The tanh lookup table of spec §3.1 and its hex file.

base[i]  = round(tanh(i/16) * 2^15)
slope[i] = round((tanh((i+1)/16) - tanh(i/16)) * 16 * 2^15)
both clamped to 32767, i = 0..127. Rounding is half-up (floor(v + 0.5)), as everywhere else.
The hex file holds the 128 bases followed by the 128 slopes, one 16-bit word per line.

Usage: python -m golden.tanh_table OUT.hex
"""
import sys

import numpy as np

from golden import params as P

SCALE = 1 << P.ACT_FRAC


def _round(v):
  return np.floor(np.asarray(v, np.float64) + 0.5).astype(np.int64)


def table():
  """Returns (base, slope), each an int64 array of TANH_SEGMENTS entries."""
  i = np.arange(P.TANH_SEGMENTS, dtype=np.float64)
  width = 1.0 / (1 << (P.PRE_FRAC - P.TANH_SEG_SHIFT))  # 1/16
  base = _round(np.tanh(i * width) * SCALE)
  slope = _round((np.tanh((i + 1) * width) - np.tanh(i * width)) / width * SCALE)
  return np.minimum(base, P.TANH_MAX), np.minimum(slope, P.TANH_MAX)


def words():
  """The 256 table words in address-map order: bases, then slopes."""
  base, slope = table()
  return np.concatenate([base, slope])


def write_hex(path):
  from golden.npz2hex import write_words
  write_words(path, words())


if __name__ == '__main__':
  write_hex(sys.argv[1])
