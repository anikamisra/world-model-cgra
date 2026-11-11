"""Acting-step parameters: from a DreamerV3 checkpoint, or a provisional set.

load_checkpoint(path): LOGDIR/ckpt/<latest>/agent.pkl (a plain pickle {'params': {...}, ...},
  see docs/HANDOFF.md) -> the policy parameters (enc/, dyn/, pol/), float32.
provisional(seed): DreamerV3's own initialization of every policy parameter, with the trained
  `_core` parameters of params/size1m_core_params.npz (Step 2 checkpoint) substituted. Good for
  bit-exactness and for exercising the numerics; NOT a trained policy (encoder, posterior and
  actor are untrained), so its accuracy numbers are provisional.
"""
import pathlib
import pickle

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
CORE_NPZ = REPO / 'params' / 'size1m_core_params.npz'
POLICY_PREFIXES = ('enc/', 'dyn/', 'pol/')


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
