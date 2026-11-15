"""Acting-step parameters: from a DreamerV3 checkpoint, an export, or a provisional set.

load_checkpoint(path): LOGDIR/ckpt/<latest>/agent.pkl (a plain pickle {'params': {...}, ...},
  see docs/HANDOFF.md) -> the policy parameters (enc/, dyn/, pol/), float32.
load_export(path): params.npz written by the Great Lakes export (every checkpoint tensor under its
  DreamerV3 name, plus the metadata keys of META_KEYS) -> exactly the ACTING_KEYS tensors, float32,
  and the metadata. Optimizer state, prior, critic, decoder, reward and continue are ignored.
provisional(seed): DreamerV3's own initialization of every policy parameter, with the trained
  `_core` parameters of params/size1m_core_params.npz (Step 2 checkpoint) substituted. Good for
  bit-exactness and for exercising the numerics; NOT a trained policy (encoder, posterior and
  actor are untrained), so its accuracy numbers are provisional.
"""
import pathlib
import pickle

import numpy as np

from fullstep.golden import model as M

REPO = pathlib.Path(__file__).resolve().parents[2]
CORE_NPZ = REPO / 'params' / 'size1m_core_params.npz'
POLICY_PREFIXES = ('enc/', 'dyn/', 'pol/')
META_KEYS = ('checkpoint_sha256', 'checkpoint_step', 'dreamerv3_commit', 'preset', 'task')


def acting_keys():
  """The tensors one acting step reads, in model.LAYERS order: kernel, bias and RMSNorm scale."""
  keys = []
  for l in M.LAYERS:
    keys += [l.name + '/kernel', l.name + '/bias'] + ([l.norm + '/scale'] if l.norm else [])
  return tuple(keys)


ACTING_KEYS = acting_keys()   # 41 tensors (379,404 values for size1m)


def load_export(path):
  """Exported params.npz -> ({name: float32 array} for ACTING_KEYS, {metadata key: value}).

  Raises KeyError naming every acting tensor the file lacks."""
  with np.load(path, allow_pickle=False) as d:
    missing = [k for k in ACTING_KEYS if k not in d.files]
    if missing:
      raise KeyError(f'{path}: missing {len(missing)} acting tensors: {", ".join(missing)}')
    params = {k: np.asarray(d[k], np.float32) for k in ACTING_KEYS}
    meta = {k: d[k].item() for k in META_KEYS if k in d.files}
  return params, meta


SIZE1M = dict(obs=24, act=6, deter=512, blocks=8, classes_flat=128, hidden=64, units=64)


def synthetic(seed=0, d=SIZE1M):
  """Random size1m-shaped acting parameters (no JAX needed): kernels ~ N(0, 1/fan_in), small
  biases, RMSNorm scales near 1. For tests of the plumbing only; not a policy."""
  rng = np.random.default_rng(seed)
  B = d['deter'] // d['blocks']
  ins = {'enc/mlp0': d['obs'], 'enc/mlp1': d['units'], 'enc/mlp2': d['units'],
         'dyn/dynin0': d['deter'], 'dyn/dynin1': d['classes_flat'], 'dyn/dynin2': d['act'],
         'dyn/obs0': d['deter'] + d['units'], 'dyn/obslogit': d['hidden'],
         'pol/mlp/linear0': d['deter'] + d['classes_flat'], 'pol/mlp/linear1': d['units'],
         'pol/mlp/linear2': d['units'], 'pol/head/action/mean': d['units'],
         'pol/head/action/stddev': d['units']}
  outs = {k: d['hidden'] if k.startswith('dyn/') else d['units'] for k in ins}
  outs['dyn/obslogit'] = d['classes_flat']
  outs['pol/head/action/mean'] = outs['pol/head/action/stddev'] = d['act']
  p = {}
  for l in M.LAYERS:
    if l.kind == 'block':
      I = B + 3 * d['hidden'] if l.name == 'dyn/dynhid0' else B
      O = B if l.name == 'dyn/dynhid0' else 3 * B
      p[l.name + '/kernel'] = rng.normal(0, I ** -0.5, (d['blocks'], I, O))
      p[l.name + '/bias'] = rng.normal(0, 0.05, d['blocks'] * O)
      n = d['blocks'] * O
    else:
      p[l.name + '/kernel'] = rng.normal(0, ins[l.name] ** -0.5, (ins[l.name], outs[l.name]))
      p[l.name + '/bias'] = rng.normal(0, 0.05, outs[l.name])
      n = outs[l.name]
    if l.norm:
      p[l.norm + '/scale'] = 1 + rng.normal(0, 0.1, n)
  return {k: v.astype(np.float32) for k, v in p.items()}


def describe(meta, path=''):
  sha = str(meta.get('checkpoint_sha256', '?'))
  return (f'export {path}: {meta.get("task", "?")} {meta.get("preset", "?")}, env step '
          f'{meta.get("checkpoint_step", "?")}, agent.pkl {sha[:8]}…{sha[-6:]}, DreamerV3 '
          f'{str(meta.get("dreamerv3_commit", "?"))[:7]}')


def load_checkpoint(path):
  with open(path, 'rb') as f:
    ckpt = pickle.load(f)
  params = ckpt['params'] if 'params' in ckpt else ckpt
  out = {k: np.asarray(v, np.float32) for k, v in params.items()
         if k.startswith(POLICY_PREFIXES) and not k.startswith('dyn/prior')
         and not k.startswith('dyn/priorlogit')}
  return out, f'checkpoint {path}'


def provisional(seed=0):
  from fullstep.golden import dreamer_ref
  ref = dreamer_ref.DreamerRef('float32', seed=seed)
  params = ref.params
  core = np.load(CORE_NPZ)
  n = 0
  for k in core.files:
    if '/' not in k:
      continue
    key = 'dyn/' + k
    assert params[key].shape == core[k].shape, (key, params[key].shape, core[k].shape)
    params[key] = core[k].astype(np.float32)
    n += 1
  step = core['checkpoint_step'].item() if 'checkpoint_step' in core.files else '?'
  return params, (f'provisional: DreamerV3 init (seed {seed}) + {n} trained _core tensors from '
                  f'params/size1m_core_params.npz (checkpoint step {step})')
