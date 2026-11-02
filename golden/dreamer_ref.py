"""The real DreamerV3 RSSM._core (third_party/dreamerv3 @ e01491f), run through ninjax.

Used by the Step 1 equivalence test and report. Requires the host venv (JAX on CPU) and
third_party/dreamerv3 on sys.path.
"""
import os
import pathlib
import sys

import numpy as np

from golden import params as P

REPO = pathlib.Path(__file__).resolve().parents[1]
os.environ.setdefault('JAX_PLATFORMS', 'cpu')
if str(REPO / 'third_party' / 'dreamerv3') not in sys.path:
  sys.path.insert(0, str(REPO / 'third_party' / 'dreamerv3'))

# size1m RSSM settings from configs.yaml (defaults + size1m + dmc_proprio).
SIZE1M_RSSM = dict(deter=512, hidden=64, stoch=32, classes=4, blocks=8, act='silu', norm='rms',
                   unimix=0.01, outscale=1.0, winit='trunc_normal_in')
WALKER_ACTION_DIM = 6


def make_core(action_dim=WALKER_ACTION_DIM):
  """Returns (core_fn, nj) where core_fn(deter, stoch, action) calls RSSM._core in float32."""
  import elements
  import embodied.jax.nets as nn
  import jax.numpy as jnp
  import ninjax as nj
  from dreamerv3 import rssm
  nn.COMPUTE_DTYPE = jnp.float32  # same as --jax.compute_dtype float32
  assert SIZE1M_RSSM['deter'] == P.DETER and SIZE1M_RSSM['blocks'] == P.BLOCKS
  act_space = {'action': elements.Space(np.float32, (action_dim,), -1, 1)}
  dyn = rssm.RSSM(act_space, name='dyn', **SIZE1M_RSSM)
  return (lambda deter, stoch, action: dyn._core(deter, stoch, action)), nj


def random_case(seed=0, n=16, action_dim=WALKER_ACTION_DIM):
  """Random inputs and random parameters for _core; returns (params, deter, stoch, action, out).

  Parameters are initialized by DreamerV3, then every one is replaced by random values at the
  scale of its initializer (biases N(0, 0.5), norm scales 1 + N(0, 0.5)), so all paths matter.
  """
  import jax
  import jax.numpy as jnp
  core, nj = make_core(action_dim)
  rng = np.random.default_rng(seed)
  stoch_n, classes = SIZE1M_RSSM['stoch'], SIZE1M_RSSM['classes']
  deter = rng.uniform(-1, 1, (n, P.DETER)).astype(np.float32)
  stoch = np.eye(classes, dtype=np.float32)[rng.integers(0, classes, (n, stoch_n))]
  action = rng.uniform(-2, 2, (n, action_dim)).astype(np.float32)  # |a| > 1 exercises the clip
  params = nj.init(core)({}, deter, stoch, action, seed=seed)
  params = {k: (rng.normal(0, 1, v.shape) * (float(np.std(np.asarray(v))) or 0.5)
                + (1.0 if k.endswith('scale') else 0.0)).astype(np.float32)
            for k, v in params.items()}
  _, out = jax.jit(nj.pure(core))({k: jnp.asarray(v) for k, v in params.items()},
                                  deter, stoch, action)
  return params, deter, stoch, action, np.asarray(out)
