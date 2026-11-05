"""One-step fixed vs float error on synthetic inputs at realistic scales (spec §6 Step 1)."""
import pytest

from golden import numerics


@pytest.mark.parametrize('seed', list(numerics.SMOKE_SEEDS))
def test_one_step_error(seed):
  r = numerics.one_step_error(seed)
  assert r['max_err'] <= numerics.ONE_STEP_MAX_ERR, r
