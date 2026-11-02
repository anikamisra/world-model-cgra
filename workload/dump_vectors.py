"""Dump GRU-step vectors from a trained DreamerV3 checkpoint (spec §3.3, Step 2).

Usage (repo root):
  .venv/bin/python workload/dump_vectors.py LOGDIR [--out vectors/size1m] [--seed 0]
      [--episodes 5] [--imagine-per-episode 4] [--observe-per-episode 2]

DreamerV3 (third_party/dreamerv3 @ e01491f) runs unchanged, with float32 compute, on the CPU.
Two wrappers record values without changing them:
  * RSSM._core is wrapped to record its inputs (deter, stoch, action as passed to _core, i.e.
    before the action normalization inside it) and its output (the new deter);
  * BlockLinear.__call__ is wrapped so the `dyngru` layer records its input x (the dynhid0
    output after RMSNorm and SiLU) and its output, the gate pre-activations.

Data:
  * episodes are read from LOGDIR/replay (chunks of one environment's consecutive steps) and
    replayed from their first step through the encoder and RSSM.observe one step at a time,
    exactly as acting does (Agent.policy). Steps picked at random become `observe` files (T = 1).
  * posterior states at random steps become starts for 15-step imagination rollouts with the
    trained policy (rssm.imagine with single=True, same body as the scan in training): `imagine`.
Every file: x, h_in, h_out [T, 8, B], pre [T, 8, 3B], stoch [T, S*C], action [T, A], W [8, B, 3B],
b [8, 3B] (checkpoint bias, no -1), and preset/commit/task/seed/checkpoint_sha256 (§3.3).
Random choices use --seed; stochastic sampling uses fixed per-step seeds.
"""
import argparse
import dataclasses
import os
import pathlib
import pickle
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'workload'))
os.environ.setdefault('JAX_PLATFORMS', 'cpu')

import run_dreamer  # noqa: E402  (sets MUJOCO_GL, sys.path; shims for env creation)
from export_params import DREAMERV3_COMMIT, load_checkpoint  # noqa: E402
from golden import params as P  # noqa: E402

IMAGINE_LENGTH = 15  # configs.yaml imag_length
CAPTURE = {}


def install_recorders():
  import embodied.jax.nets as nn
  from dreamerv3 import rssm
  if getattr(rssm.RSSM, '_wmcgra_recording', False):
    return
  core = rssm.RSSM._core

  def _core(self, deter, stoch, action):
    out = core(self, deter, stoch, action)
    CAPTURE.update(h_in=deter, stoch=stoch.reshape((stoch.shape[0], -1)), action=action, h_out=out)
    return out

  call = nn.BlockLinear.__call__

  def __call__(self, x):
    y = call(self, x)
    if self.path.endswith('/dyngru'):
      CAPTURE.update(x=x, pre=y)
    return y

  rssm.RSSM._core = _core
  nn.BlockLinear.__call__ = __call__
  rssm.RSSM._wmcgra_recording = True


def build_agent(logdir):
  """DreamerV3's own Agent for LOGDIR's config, float32 on CPU, with the checkpoint loaded."""
  import elements
  import embodied.jax.agent as jagent
  import jax
  import ruamel.yaml as yaml
  run_dreamer.install_shims()
  from dreamerv3 import main as dv3

  @dataclasses.dataclass
  class Options(jagent.Options):  # skip ahead-of-time compilation and the JAX profiler
    precompile: bool = False
    profiler: bool = False
  jagent.Options = Options

  logdir = pathlib.Path(logdir).expanduser()
  config = elements.Config(yaml.YAML(typ='safe').load((logdir / 'config.yaml').read_text()))
  config = config.update({'jax.platform': 'cpu', 'jax.compute_dtype': 'float32',
                          'logdir': str(logdir)})
  agent = dv3.make_agent(config)
  jax.config.update('jax_transfer_guard', 'allow')
  params, step, digest, ckpt_dir = load_checkpoint(logdir)
  agent.load(pickle.loads((ckpt_dir / 'agent.pkl').read_bytes()))
  return agent, config, dict(step=step, sha256=digest, params=params)


def make_step_fns(agent):
  import jax
  import ninjax as nj
  from dreamerv3.agent import sample
  model = agent.model

  def observe(dyn_carry, obs, prevact):
    reset = obs['is_first']
    _, _, tokens = model.enc({}, obs, reset, training=False, single=True)
    dyn_carry, _, _ = model.dyn.observe(dyn_carry, tokens, prevact, reset, training=False, single=True)
    return dyn_carry, {k: CAPTURE[k] for k in ('h_in', 'stoch', 'action', 'h_out', 'x', 'pre')}

  def imagine(dyn_carry):
    policy = lambda feat: sample(model.pol(model.feat2tensor(feat), 1))
    dyn_carry, _ = model.dyn.imagine(dyn_carry, policy, 1, training=False, single=True)
    return dyn_carry, {k: CAPTURE[k] for k in ('h_in', 'stoch', 'action', 'h_out', 'x', 'pre')}

  obs_fn = jax.jit(nj.pure(observe))
  img_fn = jax.jit(nj.pure(imagine))
  params = agent.params

  def run_observe(carry, obs, prevact, seed):
    _, (carry, rec) = obs_fn(params, carry, obs, prevact, seed=seed)
    return carry, rec

  def run_imagine(carry, seed):
    _, (carry, rec) = img_fn(params, carry, seed=seed)
    return carry, rec

  return run_observe, run_imagine


def step_seed(*ints):
  """Deterministic per-step PRNG seed (no Python hash: str hashing is randomized per process)."""
  v = 0
  for i in ints:
    v = (v * 1_000_003 + int(i)) % (2 ** 31 - 1)
  return np.array([v, v], np.uint32)


def load_episodes(logdir, obs_keys, n, rng):
  """Pick n episodes that start inside a replay chunk; returns list of (name, data dict)."""
  from embodied.core.chunk import Chunk
  files = sorted((pathlib.Path(logdir).expanduser() / 'replay').glob('*.npz'))
  episodes = []
  for f in files:
    data = Chunk.load(f).data
    starts = np.flatnonzero(data['is_first'])
    for s in starts:
      ends = np.flatnonzero(data['is_first'][s + 1:])
      end = s + 1 + ends[0] if len(ends) else len(data['is_first'])
      if end - s >= 64:
        episodes.append((f'{f.stem}:{s}', {k: data[k][s:end] for k in [*obs_keys, 'action']}))
  if len(episodes) < n:
    raise RuntimeError(f'only {len(episodes)} usable episodes in replay')
  pick = rng.choice(len(episodes), size=n, replace=False)
  return [episodes[i] for i in sorted(pick)]


def to_np(rec):
  return {k: np.asarray(v, np.float32) for k, v in rec.items()}


def stack(records):
  """List of per-step records (batch 1) -> §3.3 arrays."""
  G, B = P.BLOCKS, P.B
  T = len(records)
  cat = lambda k: np.concatenate([r[k] for r in records], 0)
  return dict(x=cat('x').reshape(T, G, B), h_in=cat('h_in').reshape(T, G, B),
              h_out=cat('h_out').reshape(T, G, B), pre=cat('pre').reshape(T, G, 3 * B),
              stoch=cat('stoch'), action=cat('action'))


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('logdir')
  ap.add_argument('--out', default=str(REPO / 'vectors' / 'size1m'))
  ap.add_argument('--seed', type=int, default=0)
  ap.add_argument('--episodes', type=int, default=5)
  ap.add_argument('--imagine-per-episode', type=int, default=4)
  ap.add_argument('--observe-per-episode', type=int, default=2)
  args = ap.parse_args()

  install_recorders()
  agent, config, ckpt = build_agent(args.logdir)
  run_observe, run_imagine = make_step_fns(agent)
  obs_keys = [k for k in agent.obs_space]
  W = np.asarray(ckpt['params']['dyn/dyngru/kernel'], np.float32)
  b = np.asarray(ckpt['params']['dyn/dyngru/bias'], np.float32).reshape(P.BLOCKS, 3 * P.B)
  meta = dict(preset=np.array(P.PRESET), commit=np.array(DREAMERV3_COMMIT), task=np.array(config.task),
              seed=np.array(args.seed), checkpoint_sha256=np.array(ckpt['sha256']),
              checkpoint_step=np.array(ckpt['step']))
  rng = np.random.default_rng(args.seed)
  out = pathlib.Path(args.out)
  (out / 'imagine').mkdir(parents=True, exist_ok=True)
  (out / 'observe').mkdir(parents=True, exist_ok=True)

  n_img = n_obs = 0
  for e, (name, ep) in enumerate(load_episodes(args.logdir, obs_keys, args.episodes, rng)):
    L = len(ep['action'])
    img_at = set(rng.choice(np.arange(16, L), args.imagine_per_episode, replace=False).tolist())
    obs_at = set(rng.choice(np.arange(1, L), args.observe_per_episode, replace=False).tolist())
    carry = {'deter': np.zeros((1, P.DETER), np.float32),
             'stoch': np.zeros((1, 32, 4), np.float32)}
    prevact = {'action': np.zeros((1, ep['action'].shape[-1]), np.float32)}
    for t in range(L):
      obs = {k: ep[k][t:t + 1] for k in obs_keys}
      carry, rec = run_observe(carry, obs, prevact, seed=step_seed(args.seed, e, t))
      rec = to_np(rec)
      assert np.allclose(rec['h_out'], np.asarray(carry['deter'])), 'recorder out of sync'
      prevact = {'action': ep['action'][t:t + 1].astype(np.float32)}
      if t in obs_at:
        path = out / 'observe' / f'{args.seed}_{n_obs:03d}.npz'
        np.savez_compressed(path, **stack([rec]), W=W, b=b, **meta, source=np.array('observe'),
                            origin=np.array(f'{name}+{t}'))
        n_obs += 1
      if t in img_at:
        icarry = jax_tree_copy(carry)
        recs = []
        for i in range(IMAGINE_LENGTH):
          icarry, r = run_imagine(icarry, seed=step_seed(args.seed, e, t, 1_000_000 + i))
          recs.append(to_np(r))
        arrays = stack(recs)
        assert np.array_equal(arrays['h_in'][1:], arrays['h_out'][:-1]), 'rollout not chained'
        path = out / 'imagine' / f'{args.seed}_{n_img:03d}.npz'
        np.savez_compressed(path, **arrays, W=W, b=b, **meta, source=np.array('imagine'),
                            origin=np.array(f'{name}+{t}'))
        n_img += 1
  print(f'wrote {n_img} imagine and {n_obs} observe files under {out}')


def jax_tree_copy(tree):
  return {k: np.asarray(v).copy() for k, v in tree.items()}


if __name__ == '__main__':
  main()
