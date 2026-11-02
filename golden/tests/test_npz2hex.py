"""npz2hex writes the integers of the golden model in address-map order (spec §3.3, §3.4)."""
import numpy as np
import pytest

from golden import fixed, host, npz2hex, tanh_table
from golden import params as P

T = 3


def _synthetic(path, seed, with_host):
  rng = np.random.default_rng(seed)
  arrays = dict(
      W=rng.normal(0, 0.15, (P.BLOCKS, P.B, 3 * P.B)).astype(np.float32),
      b=rng.normal(0, 0.5, (P.BLOCKS, 3 * P.B)).astype(np.float32),
      x=host.silu(rng.normal(0, 1, (T, P.BLOCKS, P.B)).astype(np.float32)),
      h_in=rng.uniform(-0.9, 0.9, (T, P.BLOCKS, P.B)).astype(np.float32),
  )
  if with_host:
    arrays['stoch'] = np.eye(4, dtype=np.float32)[rng.integers(0, 4, (T, 32))].reshape(T, -1)
    arrays['action'] = rng.uniform(-1, 1, (T, 6)).astype(np.float32)
  np.savez(path, **arrays)
  return arrays


def _core_params(seed):
  rng = np.random.default_rng(seed)
  H, D, G, B = 64, P.DETER, P.BLOCKS, P.B
  shapes = {'dynin0/kernel': (D, H), 'dynin0/bias': (H,), 'dynin0norm/scale': (H,),
            'dynin1/kernel': (128, H), 'dynin1/bias': (H,), 'dynin1norm/scale': (H,),
            'dynin2/kernel': (6, H), 'dynin2/bias': (H,), 'dynin2norm/scale': (H,),
            'dynhid0/kernel': (G, B + 3 * H, B), 'dynhid0/bias': (D,), 'dynhid0norm/scale': (D,),
            'dyngru/kernel': (G, B, 3 * B), 'dyngru/bias': (3 * D,)}
  return {k: (rng.normal(0, 0.1, s) + (1 if k.endswith('scale') else 0)).astype(np.float32)
          for k, s in shapes.items()}


def test_write_read_roundtrip(tmp_path):
  w = np.array([0, 1, -1, 32767, -32768, 12345, -12345])
  npz2hex.write_words(tmp_path / 'w.hex', w)
  assert (tmp_path / 'w.hex').read_text().splitlines()[:5] == ['0000', '0001', 'ffff', '7fff', '8000']
  assert np.array_equal(npz2hex.read_words(tmp_path / 'w.hex'), w)
  with pytest.raises(AssertionError):
    npz2hex.write_words(tmp_path / 'bad.hex', [40000])


def test_directed_file_roundtrip(tmp_path):
  d = tmp_path / 'directed'
  d.mkdir()
  a = _synthetic(d / 'synthetic.npz', 0, with_host=False)
  out = tmp_path / 'hex'
  e = npz2hex.write_test(d / 'synthetic.npz', out)
  assert np.array_equal(npz2hex.read_words(out / 'tanh_table.hex'), tanh_table.words())
  for k in range(P.BLOCKS):
    blk = out / f'block{k}'
    Wq = npz2hex.read_words(blk / 'W.hex')
    assert len(Wq) == P.WORDS_W
    # address-map order: line i*3B + j holds W_k[i][j]
    i, j = 5, 2 * P.B + 7
    assert Wq[i * 3 * P.B + j] == fixed.q_w(a['W'][k][i, j])
    assert np.array_equal(Wq, fixed.q_w(a['W'][k]).reshape(-1))
    assert np.array_equal(npz2hex.read_words(blk / 'b.hex'), fixed.q_w(fixed.fold_bias(a['b'][k])))
    assert np.array_equal(npz2hex.read_words(blk / 'h0.hex'), fixed.q_h(a['h_in'][0, k]))
    assert np.array_equal(npz2hex.read_words(blk / 'x.hex'), fixed.q_x(a['x'][:, k]).reshape(-1))
    h = npz2hex.read_words(blk / 'h_expect.hex').reshape(T, P.B)
    assert np.array_equal(h, e['h'][:, k])
  # The expected h chain is the closed loop: step t starts from step t-1's fixed-point h.
  hq = fixed.q_h(a['h_in'][0])
  for t in range(T):
    hq = fixed.step_all_blocks(fixed.q_x(a['x'][t]), hq, e['Wq'], e['bq'])
    assert np.array_equal(hq, e['h'][t])


def test_closed_loop_file_uses_host_model(tmp_path):
  d = tmp_path / 'imagine'
  d.mkdir()
  a = _synthetic(d / 'synthetic.npz', 1, with_host=True)
  core = _core_params(2)
  with pytest.raises(ValueError):
    npz2hex.write_test(d / 'synthetic.npz', tmp_path / 'nohost')
  e = npz2hex.write_test(d / 'synthetic.npz', tmp_path / 'hex', core, blocks=[0])
  assert sorted(p.name for p in (tmp_path / 'hex').iterdir()) == ['block0', 'meta.json', 'tanh_table.hex']
  # x_t comes from the host model applied to the dequantized fixed-point h of the previous step.
  hq = fixed.q_h(a['h_in'][0])
  for t in range(T):
    deter = fixed.dequantize(hq, P.H_FRAC).reshape(1, -1)
    x = host.host_f32(deter, a['stoch'][t][None], a['action'][t][None], core)[0]
    assert np.array_equal(e['xq'][t], fixed.q_x(x))
    hq = fixed.step_all_blocks(fixed.q_x(x), hq, e['Wq'], e['bq'])
    assert np.array_equal(hq, e['h'][t])
  assert np.array_equal(npz2hex.read_words(tmp_path / 'hex' / 'block0' / 'h_expect.hex'),
                        e['h'][:, 0].reshape(-1))
