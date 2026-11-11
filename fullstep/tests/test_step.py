"""Whole acting step: fixed point against the float32 reference and DreamerV3 itself."""
import numpy as np
import pytest

from fullstep.golden import fixed as FX
from fullstep.golden import float_ref
from fullstep.golden import model as M
from fullstep.golden import noise

jax = pytest.importorskip('jax')
from fullstep.golden import dreamer_ref, params_io  # noqa: E402


@pytest.fixture(scope='module')
def setup():
  params, _ = params_io.provisional(0)
  ref = dreamer_ref.DreamerRef('float32')
  ref.load_params(params)
  dims = M.make_dims(params, ref.stoch)
  return params, ref, dims


def _obs(rng):
  return {k: (rng.normal(size=s) * 2).astype(np.float32) for k, s in dreamer_ref.OBS_SHAPES.items()}


def test_float_ref_matches_dreamerv3(setup):
  params, ref, dims = setup
  rng, nr = np.random.default_rng(0), noise.XorShift64(11)
  carry, st = ref.initial(), float_ref.initial_state(dims)
  for t in range(25):
    obs, nw = _obs(rng), noise.step_noise(nr, dims.stoch, dims.act)
    carry, act, out = ref.step(carry, obs, t % 12 == 0, nw)
    st, act2, it = float_ref.step(params, dims, st, obs, t % 12 == 0, nw)
    assert np.abs(out['deter'] - it['deter']).max() < 1e-5
    assert np.abs(out['probs'] - it['probs']).max() < 1e-5
    assert np.abs(act - act2).max() < 1e-5
    st = dict(deter=out['deter'], stoch=out['stoch'], prevact=act)


def test_fixed_step_close_to_float(setup):
  params, _, dims = setup
  qp = FX.quantize_params(params)
  rng, nr = np.random.default_rng(1), noise.XorShift64(12)
  st = float_ref.initial_state(dims)
  for t in range(20):
    obs, nw = _obs(rng), noise.step_noise(nr, dims.stoch, dims.act)
    st2, act, it = float_ref.step(params, dims, st, obs, t == 0, nw)
    _, actq, itq = FX.step_fx(qp, dims, FX.quantize_state(st, dims), FX.quantize_obs(obs), t == 0, nw)
    d = FX.dequantize_internals(itq)
    assert np.abs(d['deter'] - it['deter']).max() < 5e-3
    assert np.abs(d['action'] - act).max() < 5e-3
    st = st2


def test_reset_clears_state(setup):
  params, _, dims = setup
  qp = FX.quantize_params(params)
  rng = np.random.default_rng(2)
  obs, nw = _obs(rng), noise.step_noise(noise.XorShift64(3), dims.stoch, dims.act)
  junk = dict(h=rng.integers(-30000, 30000, dims.deter), z=rng.integers(0, dims.classes, dims.stoch),
              a=rng.integers(-2048, 2048, dims.act))
  a1 = FX.step_fx(qp, dims, junk, FX.quantize_obs(obs), True, nw)[1]
  a2 = FX.step_fx(qp, dims, FX.initial_state(dims), FX.quantize_obs(obs), True, nw)[1]
  assert np.array_equal(a1, a2)


def test_gather_equals_dense(setup):
  """The array's gather mode (only the active one-hot rows) gives the dense MAC's accumulator."""
  params, _, dims = setup
  q = FX.quantize_params(params)['dyn/dynin1']
  z = np.random.default_rng(4).integers(-1, dims.classes, dims.stoch)
  dense = FX.mac_dense(FX.onehot_x(z, dims.classes), q)
  rows = [g * dims.classes + k for g, k in enumerate(z) if k >= 0]
  gather = FX.wrap32((q.b << (11 + q.bs)) + (q.W[rows] << 11).sum(0))
  assert np.array_equal(dense, gather)
