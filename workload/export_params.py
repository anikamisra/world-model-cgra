"""Export the RSSM `_core` parameters from a DreamerV3 checkpoint (spec §3.3).

Usage (repo root): .venv/bin/python workload/export_params.py LOGDIR [--out params/size1m_core_params.npz]

Reads LOGDIR/ckpt/<latest>/agent.pkl (a plain pickle; no JAX needed) and writes every `_core`
parameter (golden.host.PARAM_NAMES: dynin0/1/2, dynhid0, dyngru and the norm scales) as
float32 under its name without the 'dyn/' prefix, plus metadata:
  checkpoint_sha256  SHA256 of agent.pkl
  checkpoint_step    env step of the checkpoint (step.pkl)
  dreamerv3_commit   pinned DreamerV3 commit
  preset, task       from LOGDIR/config.yaml
Prints the SHA256 so it can be recorded in vectors/MANIFEST.md.
"""
import argparse
import hashlib
import pathlib
import pickle
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from golden import host  # noqa: E402
from golden import params as P  # noqa: E402

DREAMERV3_COMMIT = 'e01491fad6434b2245a3b8ca201dd7faedcc458c'


def latest_checkpoint(logdir):
  ckpt = pathlib.Path(logdir).expanduser() / 'ckpt'
  return ckpt / (ckpt / 'latest').read_text().strip()


def sha256(path):
  h = hashlib.sha256()
  with open(path, 'rb') as f:
    for chunk in iter(lambda: f.read(1 << 20), b''):
      h.update(chunk)
  return h.hexdigest()


def load_checkpoint(logdir):
  """Returns (params dict of numpy arrays keyed 'dyn/...', step, sha256 of agent.pkl, path)."""
  d = latest_checkpoint(logdir)
  data = pickle.loads((d / 'agent.pkl').read_bytes())
  step = int(pickle.loads((d / 'step.pkl').read_bytes()))
  return data['params'], step, sha256(d / 'agent.pkl'), d


def config_value(logdir, key):
  import ruamel.yaml as yaml
  cfg = yaml.YAML(typ='safe').load((pathlib.Path(logdir).expanduser() / 'config.yaml').read_text())
  return cfg[key]


def export(logdir, out):
  params, step, digest, ckpt_dir = load_checkpoint(logdir)
  arrays = {name: np.asarray(params['dyn/' + name], np.float32) for name in host.PARAM_NAMES}
  assert arrays['dyngru/kernel'].shape == (P.BLOCKS, P.B, 3 * P.B), arrays['dyngru/kernel'].shape
  assert arrays['dyngru/bias'].shape == (3 * P.DETER,)
  meta = dict(checkpoint_sha256=np.array(digest), checkpoint_step=np.array(step),
              dreamerv3_commit=np.array(DREAMERV3_COMMIT), preset=np.array(P.PRESET),
              task=np.array(config_value(logdir, 'task')))
  out = pathlib.Path(out)
  out.parent.mkdir(parents=True, exist_ok=True)
  np.savez(out, **arrays, **meta)
  return dict(out=str(out), checkpoint=str(ckpt_dir), step=step, sha256=digest)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('logdir')
  ap.add_argument('--out', default=str(REPO / 'params' / 'size1m_core_params.npz'))
  args = ap.parse_args()
  info = export(args.logdir, args.out)
  print(f"wrote {info['out']} from {info['checkpoint']} (step {info['step']})")
  print(f"checkpoint_sha256 {info['sha256']}")


if __name__ == '__main__':
  main()
