"""Shared helpers for the committed vector set (vectors/<preset>/{imagine,observe,directed}/*.npz)."""
import hashlib
import pathlib

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
VECTORS = REPO / 'vectors' / 'size1m'
CORE_PARAMS = REPO / 'params' / 'size1m_core_params.npz'
SOURCES = ('imagine', 'observe', 'directed')


def files(source=None, root=VECTORS):
  sources = SOURCES if source is None else (source,)
  return [p for s in sources for p in sorted((root / s).glob('*.npz'))]


def load(path):
  with np.load(path) as f:
    return {k: f[k] for k in f.files}


def core_params(path=CORE_PARAMS):
  from golden import host
  d = load(path)
  return {k: d[k] for k in host.PARAM_NAMES}, d


def sha256(path):
  h = hashlib.sha256()
  with open(path, 'rb') as f:
    for chunk in iter(lambda: f.read(1 << 20), b''):
      h.update(chunk)
  return h.hexdigest()
