"""float_ref + host.core_step must match the real RSSM._core of the pinned DreamerV3.

golden.dreamer_ref instantiates the RSSM through ninjax with the size1m configuration values
(passed explicitly; the class defaults differ), float32 compute, random init, then replaces
every parameter with random values so biases and norm scales matter. 16 random inputs; all 8
blocks compared. Spec §6 Step 1: max abs difference <= 1e-5.
"""
import numpy as np
import pytest

from golden import host, numerics
from golden import params as P

pytest.importorskip('jax')
pytest.importorskip('ninjax')


@pytest.fixture(scope='module')
def case():
  from golden import dreamer_ref
  return dreamer_ref.random_case(seed=0)


def test_param_names_and_shapes(case):
  params = case[0]
  missing = {'dyn/' + n for n in host.PARAM_NAMES} - set(params)
  assert not missing, sorted(missing)
  assert params['dyn/dyngru/kernel'].shape == (P.BLOCKS, P.B, 3 * P.B)
  assert params['dyn/dyngru/bias'].shape == (3 * P.DETER,)
  assert params['dyn/dynhid0norm/scale'].shape == (P.DETER,)


def test_core_step_matches_dreamer(case):
  params, deter, stoch, action, ref = case
  p = {n: params['dyn/' + n] for n in host.PARAM_NAMES}
  ours = host.core_step(deter, stoch, action, p)
  assert ours.dtype == np.float32 and ours.shape == ref.shape
  per_block = np.abs(ours - ref).reshape(len(ref), P.BLOCKS, P.B).max(axis=(0, 2))
  assert per_block.max() <= numerics.DREAMER_TOL, f'max |diff| per block: {per_block}'


def test_gate_layout_is_per_block(case):
  """Swapping the reset and update gates must break the match (guards the slicing)."""
  params, deter, stoch, action, ref = case
  p = {n: params['dyn/' + n].copy() for n in host.PARAM_NAMES}
  B = P.B
  k = p['dyngru/kernel']
  p['dyngru/kernel'] = np.concatenate([k[..., 2 * B:], k[..., B:2 * B], k[..., :B]], -1)
  assert np.abs(host.core_step(deter, stoch, action, p) - ref).max() > 1e-2
