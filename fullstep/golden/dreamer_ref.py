"""DreamerV3's own acting step (Agent.policy, third_party/dreamerv3 @ e01491f) with injected noise.

This is the accuracy reference for the full acting step. It runs the real DreamerV3 modules
(encoder, RSSM.observe, actor MLPHead) through ninjax and jax.jit, in float32 or bfloat16
(DreamerV3's `jax.compute_dtype`).

The two random draws of a step are replaced by inverse-CDF sampling from noise the caller
supplies, so that every implementation (fp32, bf16, fixed point) can be run on the *same*
randomness (common random numbers). DreamerV3's distributions are kept exactly:
  * posterior z: Categorical with unimix. DreamerV3 samples with Gumbel-max; here group g takes
    the first class k with u_g < cdf_k, u_g = U16_g / 2^16. Same distribution.
  * action: bounded normal, a = tanh(mean) + std * eps. DreamerV3 draws eps ~ N(0, 1); here
    eps = gauss_exact(word) (fullstep.golden.noise). Same distribution.
The patched samplers also return what they sampled from (unimix probabilities, tanh(mean), std),
so the deterministic part of each distribution can be compared directly.

Usage:
  ref = DreamerRef(dtype='float32')            # builds the model, DreamerV3-initialized params
  ref.load_params(params)                      # optional: flat {name: np.ndarray}
  carry = ref.initial()
  carry, act, out = ref.step(carry, obs, is_first, noise_words)
"""
import os
import pathlib
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
os.environ.setdefault('JAX_PLATFORMS', 'cpu')
os.environ.setdefault('MUJOCO_GL', 'disable')
if str(REPO / 'third_party' / 'dreamerv3') not in sys.path:
  sys.path.insert(0, str(REPO / 'third_party' / 'dreamerv3'))

from fullstep.golden import noise as noise_lib  # noqa: E402

# Walker-walk spaces as DreamerV3 sees them after main.wrap_env (UnifyDtypes -> float32).
OBS_SHAPES = {'height': (), 'orientations': (14,), 'velocity': (9,)}
ACT_DIM = 6

# Set inside the traced policy call: the noise to sample with, and what the samplers saw.
_NOISE = {}
_CAPTURE = {}


def _patch_samplers():
  """Replace Categorical / Normal sampling by inverse-CDF sampling from _NOISE."""
  import jax
  import jax.numpy as jnp
  from embodied.jax import outs

  def categorical_sample(self, seed, shape=()):
    del seed
    assert shape == ()
    probs = jax.nn.softmax(self.logits.astype(jnp.float32), -1)  # unimix is already in logits
    cdf = jnp.cumsum(probs, -1)
    u = _NOISE['u'].reshape(cdf.shape[:-1] + (1,))
    idx = jnp.minimum(jnp.sum((cdf <= u).astype(jnp.int32), -1), probs.shape[-1] - 1)
    _CAPTURE['probs'] = probs
    _CAPTURE['z_sampled'] = idx
    force = _NOISE['force_z'].reshape(idx.shape)
    return jnp.where(force >= 0, force, idx)

  def normal_sample(self, seed, shape=()):
    del seed
    assert shape == ()
    eps = _NOISE['eps'].reshape(self.mean.shape)
    _CAPTURE['mean'] = self.mean
    _CAPTURE['std'] = self.stddev
    return eps * self.stddev + self.mean

  outs.Categorical.sample = categorical_sample
  outs.Normal.sample = normal_sample


def load_config(preset='size1m', task_config='dmc_proprio'):
  import elements
  import ruamel.yaml as yaml
  path = REPO / 'third_party' / 'dreamerv3' / 'dreamerv3' / 'configs.yaml'
  configs = yaml.YAML(typ='safe').load(path.read_text())
  config = elements.Config(configs['defaults'])
  for name in [preset, task_config]:
    config = config.update(configs[name])
  return config


class DreamerRef:

  def __init__(self, dtype='float32', preset='size1m', seed=0):
    import elements
    import embodied.jax.nets as nn
    import jax
    import jax.numpy as jnp
    import ninjax as nj
    from dreamerv3 import agent as agent_lib

    self.jnp = jnp
    self.dtype = dtype
    nn.COMPUTE_DTYPE = {'float32': jnp.float32, 'bfloat16': jnp.bfloat16}[dtype]
    _patch_samplers()
    config = load_config(preset)
    self.config = config
    self.stoch = config.agent.dyn.rssm.stoch
    obs_space = {k: elements.Space(np.float32, s) for k, s in OBS_SHAPES.items()}
    obs_space.update({
        'reward': elements.Space(np.float32),
        'is_first': elements.Space(bool), 'is_last': elements.Space(bool),
        'is_terminal': elements.Space(bool)})
    act_space = {'action': elements.Space(np.float32, (ACT_DIM,), -1.0, 1.0)}
    agent_config = elements.Config(
        **config.agent, logdir='/nonexistent', seed=seed, jax=config.jax,
        batch_size=config.batch_size, batch_length=config.batch_length,
        replay_context=config.replay_context, report_length=config.report_length,
        replica=0, replicas=1)
    # The inner model only (embodied.jax.Agent.__new__ would also build meshes and shardings).
    model = object.__new__(agent_lib.Agent)
    model.__init__(obs_space, act_space, agent_config)
    self.model = model

    def policy(carry, obs, u, eps, force_z):
      _NOISE['u'], _NOISE['eps'], _NOISE['force_z'] = u, eps, force_z
      _CAPTURE.clear()
      carry, act, _ = model.policy(carry, obs)
      return carry, act, dict(_CAPTURE)

    carry = model.init_policy(1)
    obs = self._obs_batch({k: np.zeros(s, np.float32) for k, s in OBS_SHAPES.items()}, True)
    u = jnp.full((1, self.stoch), 0.5, jnp.float32)
    eps = jnp.zeros((1, ACT_DIM), jnp.float32)
    params = nj.init(policy)({}, carry, obs, u, eps, self._no_force(), seed=seed)
    self.params = {k: np.asarray(v, np.float32) for k, v in params.items()}
    self._policy = jax.jit(nj.pure(policy))
    self._seed = jax.random.PRNGKey(seed)  # unused by the patched samplers, required by ninjax

  def _no_force(self):
    return self.jnp.full((1, self.stoch), -1, self.jnp.int32)

  def _obs_batch(self, obs, is_first):
    jnp = self.jnp
    out = {k: jnp.asarray(np.asarray(obs[k], np.float32)[None]) for k in OBS_SHAPES}
    out['is_first'] = jnp.asarray([bool(is_first)])
    out['is_last'] = jnp.asarray([False])
    out['is_terminal'] = jnp.asarray([False])
    out['reward'] = jnp.zeros((1,), jnp.float32)
    return out

  def load_params(self, params):
    """Replace the parameters (flat dict with DreamerV3 checkpoint names, float32)."""
    missing = set(self.params) - set(params)
    assert not missing, sorted(missing)[:10]
    for k in self.params:
      assert params[k].shape == self.params[k].shape, (k, params[k].shape, self.params[k].shape)
    self.params = {k: np.asarray(params[k], np.float32) for k in self.params}
    self._jparams = None

  def initial(self):
    """Initial carry (enc, dyn, dec, prevact) for batch 1."""
    return self.model.init_policy(1)

  def step(self, carry, obs, is_first, noise_words, force_z=None):
    """One acting step. noise_words: dict(u16=[S] uint16, g32=[A] uint32) (fullstep.golden.noise).

    force_z [S] (optional): use these posterior classes instead of the sampled ones (the sample
    is still reported as z_sampled), to test the actor on the reference's z.
    Returns (carry, action [A] float32, out) where out has float32 numpy arrays: deter [D],
    stoch [S, C] (one-hot), probs [S, C] (unimix), z_sampled [S], mean [A] (= tanh of the head),
    std [A].
    """
    jnp = self.jnp
    if getattr(self, '_jparams', None) is None:
      self._jparams = {k: jnp.asarray(v) for k, v in self.params.items()}
    u = jnp.asarray(noise_lib.u16_to_float(noise_words['u16'])[None], jnp.float32)
    eps = jnp.asarray(noise_lib.gauss_exact(noise_words['g32'])[None], jnp.float32)
    fz = self._no_force() if force_z is None else jnp.asarray(np.asarray(force_z)[None], jnp.int32)
    _, (carry, act, cap) = self._policy(
        self._jparams, carry, self._obs_batch(obs, is_first), u, eps, fz, seed=self._seed)
    dyn_carry = carry[1]
    f = lambda x: np.asarray(jnp.asarray(x, jnp.float32), np.float32)[0]
    out = dict(deter=f(dyn_carry['deter']), stoch=f(dyn_carry['stoch']),
               probs=f(cap['probs']), mean=f(cap['mean']), std=f(cap['std']),
               z_sampled=np.asarray(cap['z_sampled'])[0])
    return carry, f(act['action']), out
