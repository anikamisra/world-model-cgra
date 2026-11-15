"""Trained-weight plumbing: the export loader and the trace-replay samplers (Gumbel z, given eps)."""
import numpy as np
import pytest

from fullstep.golden import fixed as FX
from fullstep.golden import float_ref
from fullstep.golden import model as M
from fullstep.golden import params_io


@pytest.fixture(scope='module')
def setup():
  params = params_io.synthetic(0)
  return params, M.make_dims(params, 32)


def test_acting_keys_size1m(setup):
  params, _ = setup
  assert len(params_io.ACTING_KEYS) == 41
  assert sum(params[k].size for k in params_io.ACTING_KEYS) == 379_404


def test_load_export_roundtrip(setup, tmp_path):
  params, _ = setup
  extra = {'dyn/prior0/kernel': np.ones((4, 4), np.float32), 'opt/m/enc/mlp0/kernel': np.ones(3, np.float32),
           'val/mlp0/kernel': np.ones(2, np.float32)}
  meta = dict(checkpoint_sha256=np.array('ab' * 32), checkpoint_step=np.array(1100000, np.int64),
              dreamerv3_commit=np.array('e01491fad6434b2245a3b8ca201dd7faedcc458c'),
              preset=np.array('size1m'), task=np.array('dmc_walker_walk'))
  f = tmp_path / 'params.npz'
  np.savez(f, **params, **extra, **meta)
  got, m = params_io.load_export(f)
  assert set(got) == set(params_io.ACTING_KEYS)
  assert all(np.array_equal(got[k], params[k]) for k in got)
  assert m['checkpoint_step'] == 1100000 and m['preset'] == 'size1m' and m['task'] == 'dmc_walker_walk'
  assert 'env step 1100000' in params_io.describe(m)
  bad = dict(params)
  del bad['pol/mlp/norm2/scale']
  np.savez(tmp_path / 'bad.npz', **bad)
  with pytest.raises(KeyError, match='pol/mlp/norm2/scale'):
    params_io.load_export(tmp_path / 'bad.npz')


def test_gumbel_sampler_is_argmax_and_has_the_right_distribution():
  rng = np.random.default_rng(0)
  probs = float_ref.unimix_probs(rng.normal(size=(1, 4)) * 2)
  g = rng.gumbel(size=(200_000, 1, 4))
  idx = np.array([float_ref.sample_gumbel(probs, gi)[0] for gi in g[:50]])
  assert np.array_equal(idx, np.argmax(np.log(probs[0]) + g[:50, 0], -1))
  freq = np.bincount(np.argmax(np.log(probs[0]) + g[:, 0], -1), minlength=4) / len(g)
  assert np.abs(freq - probs[0]).max() < 5e-3


def test_fixed_gumbel_categorical_matches_float_probs():
  rng = np.random.default_rng(1)
  wf = 14
  logits = rng.normal(size=(32, 4)) * 3
  acc = np.round(logits * 2.0 ** (11 + wf)).astype(np.int64)
  g = rng.gumbel(size=(32, 4))
  idx, probs, _ = FX.categorical_gumbel_fx(acc, wf, g)
  pf = float_ref.unimix_probs(logits)
  assert np.abs(probs - pf).max() < 2e-3
  ref = np.argmax(np.log(pf) + g, -1)
  margin = np.sort(np.log(pf) + g, -1)
  clear = margin[:, -1] - margin[:, -2] > 1e-2       # far from a tie: must agree
  assert np.array_equal(idx[clear], ref[clear])


def test_trace_mode_step_fixed_close_to_float(setup):
  """Same Gumbel and eps noise into both models: z agrees, h and action stay close."""
  params, dims = setup
  rng = np.random.default_rng(2)
  st = float_ref.initial_state(dims)
  calib = FX.calibrate(params, dims, _steps(params, dims, np.random.default_rng(3), 30))
  qp = FX.quantize_params(params, calib)
  zs, zt = 0, 0
  for t in range(25):
    obs = {k: rng.normal(size=s).astype(np.float32) * 2 for k, s in _OBS.items()}
    nw = dict(gumbel=rng.gumbel(size=(dims.stoch, dims.classes)), eps=rng.normal(size=dims.act))
    st2, act, it = float_ref.step(params, dims, st, obs, t == 0, nw)
    _, actq, itq = FX.step_fx(qp, dims, FX.quantize_state(st, dims), FX.quantize_obs(obs), t == 0, nw)
    d = FX.dequantize_internals(itq)
    assert np.abs(d['deter'] - it['deter']).max() < 5e-3
    assert np.abs(d['logits'] - it['logits']).max() < 5e-2
    same = np.array_equal(itq['z_sampled'], it['z'])
    zs, zt = zs + int(np.sum(itq['z_sampled'] == it['z'])), zt + dims.stoch
    if same:
      assert np.abs(d['action'] - act).max() < 1e-2
    st = st2
  assert zs / zt > 0.97


_OBS = {'height': (1,), 'orientations': (14,), 'velocity': (9,)}


def _steps(params, dims, rng, n):
  st = float_ref.initial_state(dims)
  for t in range(n):
    obs = {k: rng.normal(size=s).astype(np.float32) * 2 for k, s in _OBS.items()}
    nw = dict(gumbel=rng.gumbel(size=(dims.stoch, dims.classes)), eps=rng.normal(size=dims.act))
    yield st, obs, t == 0, nw
    st = float_ref.step(params, dims, st, obs, t == 0, nw)[0]


def test_trace_check_end_to_end(tmp_path):
  """Export + trace files -> trace_check report; a generous threshold passes, a tiny one fails."""
  import json
  from fullstep.eval import trace_check as TC
  params = params_io.synthetic(1)
  meta = dict(checkpoint_sha256=np.array('cd' * 32), checkpoint_step=np.array(24768, np.int64),
              dreamerv3_commit=np.array('e01491fad6434b2245a3b8ca201dd7faedcc458c'),
              preset=np.array('size1m'), task=np.array('dmc_walker_walk'))
  np.savez(tmp_path / 'params.npz', **params, **meta)
  np.savez(tmp_path / 'trace.npz', **TC.synthetic_trace(params, episodes=2, steps=25, seed=4))
  loose = {k: {'p99': 1.0, 'p99.9': 1.0, 'max': 1.0} for k in TC.STATE_TENSORS + TC.ACTOR_TENSORS}
  for name, scale in (('loose', 1.0), ('tight', 1e-9)):
    thr = {k: {s: v * scale for s, v in d.items()} for k, d in loose.items()}
    thr['z_mismatch'] = 0.05 * scale
    (tmp_path / f'{name}.json').write_text(json.dumps({'strict': thr, 'jit': thr}))
    js = TC.main(['--params', str(tmp_path / 'params.npz'), '--trace', str(tmp_path / 'trace.npz'),
                  '--summary', str(tmp_path / f'{name}.json'), '--out', str(tmp_path / name)])
    assert js['verdict']['all'] is (name == 'loose')
    assert js['float_port']['h']['max'] == 0.0
    assert (tmp_path / f'{name}.md').exists()
