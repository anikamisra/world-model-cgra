"""Exhaustive sweep of all 65,536 Q4.11 inputs (spec §3.1 and §6 Step 1)."""
import numpy as np

from golden import fixed, numerics, tanh_table
from golden import params as P


def test_tanh_and_sigmoid_max_error():
  e = numerics.activation_errors()
  assert e['inputs'] == 1 << 16
  assert e['tanh_max_err'] <= numerics.TANH_MAX_ERR, e
  assert e['sigmoid_max_err'] <= numerics.SIGMOID_MAX_ERR, e


def test_table_definition():
  base, slope = tanh_table.table()
  assert len(base) == len(slope) == P.TANH_SEGMENTS
  i = np.arange(P.TANH_SEGMENTS)
  assert np.array_equal(base, np.minimum(np.floor(np.tanh(i / 16) * 32768 + 0.5), 32767))
  assert np.array_equal(
      slope, np.minimum(np.floor((np.tanh((i + 1) / 16) - np.tanh(i / 16)) * 16 * 32768 + 0.5), 32767))
  assert base[0] == 0 and base.max() <= 32767 and slope.min() >= 0
  w = tanh_table.words()
  assert len(w) == P.WORDS_TANH and np.array_equal(w[:128], base) and np.array_equal(w[128:], slope)


def test_tanh_odd_and_saturating():
  x = np.arange(1, 1 << 15, dtype=np.int64)
  assert np.array_equal(fixed.tanh_fx(-x), -fixed.tanh_fx(x))
  assert fixed.tanh_fx(0) == 0
  big = np.arange(8 << 11, 1 << 15)                       # |x| >= 8
  assert np.all(fixed.tanh_fx(big) == 32767) and np.all(fixed.tanh_fx(-big) == -32767)
  x = np.arange(-(1 << 15), 1 << 15)
  out = fixed.tanh_fx(x)
  assert out.min() >= -32767 and out.max() <= 32767
  # base and slope are rounded independently (spec §3.1), so at a few segment boundaries the
  # end of segment i lands 1 LSB above base[i+1]: dips of exactly 1 LSB, only at boundaries.
  d = np.diff(out)
  dips = np.where(d < 0)[0]
  assert d.min() >= -1
  assert np.all((np.abs(x[dips + 1]) & P.TANH_OFF_MASK == 0) | (np.abs(x[dips]) & P.TANH_OFF_MASK == 0))
  assert len(dips) <= 4


def test_sigmoid_range_and_near_monotonic():
  out = fixed.sigmoid_fx(np.arange(-(1 << 15), 1 << 15))
  assert out.min() >= 0 and out.max() <= 32767
  assert np.diff(out).min() >= -1  # inherits tanh's 1-LSB boundary dips
  assert fixed.sigmoid_fx(0) == 16384


def test_committed_table_hex_is_fresh():
  """golden/tanh_table.hex (shared by all RTL tests) must equal the generated table."""
  from golden import npz2hex
  from golden.tests.conftest import REPO
  assert np.array_equal(npz2hex.read_words(REPO / 'golden' / 'tanh_table.hex'), tanh_table.words())
