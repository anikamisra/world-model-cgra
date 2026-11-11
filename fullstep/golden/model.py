"""The acting step as a list of layers, shared by the float reference, the fixed-point golden model
and the cycle model.

One acting step (DreamerV3 Agent.policy with the simple encoder, RSSM.observe and the actor):

  obs --symlog--> enc/mlp0..2 (Linear, RMSNorm, SiLU) -----------------------------> tokens
  h, z, a_prev --(reset masks them)--> dynin0(h) | dynin1(z) | dynin2(clip(a_prev))  (Linear, RMSNorm, SiLU)
  per block k: [h_k, x0, x1, x2] --dynhid0 (BlockLinear)--> RMSNorm over all blocks, SiLU --> xg
  per block k: xg_k --dyngru (BlockLinear)--> GRU gates with h_k --> h'
  [h', tokens] --obs0 (Linear, RMSNorm, SiLU)--> obslogit (Linear) --> categorical(unimix) --> z'
  [h', onehot(z')] --pol/mlp/linear0..2 (Linear, RMSNorm, SiLU)--> mean, stddev (Linear)
  a = tanh(mean) + (lo + (hi - lo) sigmoid(stddev + 2)) * eps

Every Linear is described by a LayerSpec. Dimensions come from the parameters themselves, so
the same code runs any preset.
"""
import dataclasses

import numpy as np


@dataclasses.dataclass(frozen=True)
class LayerSpec:
  name: str          # parameter prefix, e.g. 'dyn/dynin0'
  kind: str          # 'dense' | 'block'
  epilogue: str      # 'norm_silu' | 'gru' | 'raw' | 'quant'
  norm: str = ''     # parameter prefix of the RMSNorm scale
  inputs: tuple = () # operand segments in order (names of vectors), for the cycle model / docs


LAYERS = (
    LayerSpec('enc/mlp0', 'dense', 'norm_silu', 'enc/mlp0norm', ('obs_symlog',)),
    LayerSpec('enc/mlp1', 'dense', 'norm_silu', 'enc/mlp1norm', ('enc0',)),
    LayerSpec('enc/mlp2', 'dense', 'norm_silu', 'enc/mlp2norm', ('enc1',)),
    LayerSpec('dyn/dynin0', 'dense', 'norm_silu', 'dyn/dynin0norm', ('h',)),
    LayerSpec('dyn/dynin1', 'dense', 'norm_silu', 'dyn/dynin1norm', ('z',)),
    LayerSpec('dyn/dynin2', 'dense', 'norm_silu', 'dyn/dynin2norm', ('a_prev',)),
    LayerSpec('dyn/dynhid0', 'block', 'norm_silu', 'dyn/dynhid0norm', ('h_k', 'x0', 'x1', 'x2')),
    LayerSpec('dyn/dyngru', 'block', 'gru', '', ('xg_k',)),
    LayerSpec('dyn/obs0', 'dense', 'norm_silu', 'dyn/obs0norm', ('h_new', 'tokens')),
    LayerSpec('dyn/obslogit', 'dense', 'raw', '', ('o',)),
    LayerSpec('pol/mlp/linear0', 'dense', 'norm_silu', 'pol/mlp/norm0', ('h_new', 'z_new')),
    LayerSpec('pol/mlp/linear1', 'dense', 'norm_silu', 'pol/mlp/norm1', ('p0',)),
    LayerSpec('pol/mlp/linear2', 'dense', 'norm_silu', 'pol/mlp/norm2', ('p1',)),
    LayerSpec('pol/head/action/mean', 'dense', 'quant', '', ('p2',)),
    LayerSpec('pol/head/action/stddev', 'dense', 'quant', '', ('p2',)),
)
LAYER = {l.name: l for l in LAYERS}

OBS_KEYS = ('height', 'orientations', 'velocity')  # DictConcat order (sorted keys)
RMS_EPS = 1e-4
UNIMIX = 0.01
MINSTD, MAXSTD = 0.1, 1.0
UPDATE_BIAS = -1.0   # update = sigmoid(g_u - 1)


@dataclasses.dataclass(frozen=True)
class Dims:
  obs: int
  act: int
  deter: int
  blocks: int
  stoch: int
  classes: int
  hidden: int
  units: int

  @property
  def B(self):
    return self.deter // self.blocks


def make_dims(params, stoch):
  """Dimensions of the acting step from the parameter shapes (stoch: number of groups)."""
  stoch_flat = params['dyn/dynin1/kernel'].shape[0]
  assert params['dyn/obslogit/kernel'].shape[1] == stoch_flat and stoch_flat % stoch == 0
  return Dims(obs=params['enc/mlp0/kernel'].shape[0],
              act=params['pol/head/action/mean/kernel'].shape[1],
              deter=params['dyn/dynin0/kernel'].shape[0],
              blocks=params['dyn/dyngru/kernel'].shape[0],
              stoch=stoch, classes=stoch_flat // stoch,
              hidden=params['dyn/dynin0/kernel'].shape[1],
              units=params['enc/mlp0/kernel'].shape[1])


def concat_obs(obs):
  """Observation dict -> flat float vector in DictConcat order."""
  return np.concatenate([np.asarray(obs[k], np.float64).reshape(-1) for k in OBS_KEYS])


def mac_count(params, dims):
  """Dense multiply-accumulates per acting step, per layer (one-hot inputs counted densely)."""
  out = {}
  for l in LAYERS:
    W = params[l.name + '/kernel']
    out[l.name] = int(np.prod(W.shape))
  return out
