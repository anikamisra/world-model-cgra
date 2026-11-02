import os
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
os.environ.setdefault('JAX_PLATFORMS', 'cpu')
for p in (REPO, REPO / 'third_party' / 'dreamerv3'):
  if str(p) not in sys.path:
    sys.path.insert(0, str(p))
