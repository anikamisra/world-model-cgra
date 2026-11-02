"""The generated parameter files must match params/gru_params.yaml (spec §3.4)."""
import subprocess
import sys

from golden import params as P
from golden.tests.conftest import REPO


def test_generated_files_up_to_date():
  r = subprocess.run([sys.executable, str(REPO / 'params' / 'gen_params.py'), '--check'],
                     capture_output=True, text=True)
  assert r.returncode == 0, r.stdout + r.stderr


def test_address_map_matches_spec():
  # Spec §3.4 table at B = 64.
  assert (P.ADDR_W, P.ADDR_B, P.ADDR_X, P.ADDR_H, P.ADDR_TANH) == (0x0000, 0x3000, 0x30C0, 0x3100, 0x3140)
  assert P.ADDR_TANH + P.WORDS_TANH - 1 == 0x323F and P.ADDR_WORDS == 12864
