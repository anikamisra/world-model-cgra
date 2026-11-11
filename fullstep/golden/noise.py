"""Randomness of one acting step: the on-chip RNG and the exact float mappings of its words.

Per acting step the array draws, in this order, from one xorshift64 stream:
  * S words for the posterior sample, one per stochastic group; the top 16 bits are U16 and the
    group samples with u = U16 / 2^16 (inverse CDF, fullstep.golden.fixed.categorical_fx);
  * A words for the action noise, one per action dimension, mapped to eps ~ N(0, 1)
    (gauss_exact here, fullstep.golden.sfu.gauss_icdf_fx in fixed point).
The host can also write the words itself (verification mode), which is how every
implementation is run on the same randomness.

Word -> Gaussian: sign = bit 31 (1 -> negative), w = bits 30..0, tail probability
t = (w + 0.5) * 2^-32 in (0, 1/2), eps = sign * Phi^-1(1 - t). Exactly N(0, 1) up to the
2^-32 discretization.
"""
import numpy as np

MASK64 = (1 << 64) - 1


class XorShift64:
  """Marsaglia xorshift64 (13, 7, 17). Output = high 32 bits of the state after each update."""

  def __init__(self, seed):
    self.state = int(seed) & MASK64
    assert self.state != 0, 'xorshift64 state must be nonzero'

  def next32(self):
    s = self.state
    s ^= (s << 13) & MASK64
    s ^= s >> 7
    s ^= (s << 17) & MASK64
    self.state = s
    return s >> 32

  def words(self, n):
    return np.array([self.next32() for _ in range(n)], np.uint64).astype(np.uint32)


def step_noise(rng, stoch, act_dim):
  """Draw one acting step's words: dict(u16=[stoch] uint16, g32=[act_dim] uint32)."""
  zw = rng.words(stoch)
  return dict(u16=(zw >> 16).astype(np.uint16), g32=rng.words(act_dim))


def u16_to_float(u16):
  return (np.asarray(u16, np.float64) / 65536.0)


def gauss_tail_prob(g32):
  """(negative, t) of each word: t = (w + 0.5) * 2^-32 with w = the low 31 bits."""
  g = np.asarray(g32, np.uint64)
  neg = (g >> np.uint64(31)) & np.uint64(1)
  w = (g & np.uint64(0x7FFFFFFF)).astype(np.float64)
  return neg.astype(bool), (w + 0.5) * 2.0 ** -32


def gauss_exact(g32):
  """eps = sign * Phi^-1(1 - t) in float64."""
  from scipy.special import ndtri
  neg, t = gauss_tail_prob(g32)
  mag = -ndtri(t)
  return np.where(neg, -mag, mag)
