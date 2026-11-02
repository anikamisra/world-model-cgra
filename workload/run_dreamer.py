"""Launch DreamerV3 (third_party/dreamerv3 @ e01491f) unchanged, with two portability shims.

Usage (from the repo root, inside the project venv):
    .venv/bin/python workload/run_dreamer.py --logdir DIR --configs dmc_proprio ... [any DreamerV3 flags]

Shims (applied by monkeypatching; third_party/ is never edited):
  1. MUJOCO_GL defaults to 'disable'. DreamerV3's dmc.py would otherwise pick 'egl', which
     doesn't exist on macOS and needs a GPU/EGL stack on Linux.
  2. With proprioceptive inputs only (env.dmc.image False), dmc.py still renders a 64x64
     frame every step into the logging-only key 'log/image'. Agents drop 'log/*' keys from
     their observation space, so the frame never reaches the model. We return a blank frame
     instead of rendering, so no OpenGL is needed. Image-based configs are left untouched.
"""
import os
import pathlib
import sys

os.environ.setdefault('MUJOCO_GL', 'disable')

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'third_party' / 'dreamerv3'))

import numpy as np  # noqa: E402


def install_shims():
  import embodied.envs.dmc as dmc
  if getattr(dmc.DMC, '_wmcgra_patched', False):
    return
  original_init = dmc.DMC.__init__

  def __init__(self, *args, **kwargs):
    original_init(self, *args, **kwargs)
    if not self._image:
      blank = np.zeros(tuple(self._size) + (3,), np.uint8)
      self._dmenv.physics.render = lambda *a, **k: blank

  dmc.DMC.__init__ = __init__
  dmc.DMC._wmcgra_patched = True


def main(argv):
  install_shims()
  from dreamerv3 import main as dreamer_main
  dreamer_main.main(argv)


if __name__ == '__main__':
  main(sys.argv[1:])
