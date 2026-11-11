"""Copy of main's tb/gru_block/test_protocol.py for the weight-stationary block (fullstep/tb/ws_block/run_ws.py).

One change: the reset that interrupts step 2 comes GB_RESET_AT cycles after start (main: 1000, during
gru 4x4's first configuration load, before any h word is written). The weight-stationary step finishes
in about 815 cycles, so run_ws.py sets GB_RESET_AT = 100: still before the first h write (the gating
unit's first write is about cycle 220), which is what the check "h untouched by the interrupted step"
needs. The check names that mention the configuration are kept as in main (this block has none).

Main's docstring follows.
cocotb test of gru_block's host protocol edge cases (spec §3.4; driven by tb/gru_block/run_protocol.py).

On one rollout vector (block 0), against h_expect (golden.fixed closed loop):
  1. step 0, with interference while busy: a second start pulse and host writes to h[0] and W[0]
     must all be ignored; h after done must be bit-exact and the step take the regression's cycles;
  2. `done` is a one-cycle pulse and `busy` is low after it;
  3. step 1 started as soon as possible after reading h: bit-exact;
  4. step 2 interrupted by a synchronous reset while busy (during the first configuration load):
     busy drops, h is untouched; a fresh start then completes step 2 bit-exact (the configuration
     is reloaded after reset);
  5. host addresses past the map: writes are ignored and reads return 0.
Writes {checks: {name: bool}, cycles: [...], failures: [...]} to GB_RESULT_JSON.
"""
import json
import os
from pathlib import Path

import cocotb
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout
from cocotb.utils import get_sim_time

from golden import params as P
from test_gru_block import host_read, host_write, read_hex

PERIOD_NS = 10


async def pulse_start(dut):
  await FallingEdge(dut.clk)
  dut.start.value = 1
  await RisingEdge(dut.clk)
  t0 = get_sim_time(units='ns')
  await FallingEdge(dut.clk)
  dut.start.value = 0
  return t0


async def wait_done(dut, t0):
  await with_timeout(RisingEdge(dut.done), 2_000_000, 'us')
  cycles = round((get_sim_time(units='ns') - t0) / PERIOD_NS)
  await FallingEdge(dut.clk)
  pulse_ok = int(dut.done.value) == 1 and int(dut.busy.value) == 0
  await FallingEdge(dut.clk)
  pulse_ok = pulse_ok and int(dut.done.value) == 0  # one cycle only
  return cycles, pulse_ok


@cocotb.test()
async def protocol(dut):
  hexdir = Path(os.environ['GB_HEX'])
  ref_cycles = int(os.environ['GB_REF_CYCLES'])
  B = P.B
  checks, failures, cycles = {}, [], []

  def check(name, ok, detail=''):
    checks[name] = bool(ok)
    if not ok:
      failures.append(f'{name}: {detail}')

  dut.rst.value = 1
  for _ in range(3):
    await FallingEdge(dut.clk)
  dut.rst.value = 0
  await host_write(dut, P.ADDR_TANH, read_hex(os.environ['GB_TANH']))
  W = read_hex(hexdir / 'W.hex')
  await host_write(dut, P.ADDR_W, W)
  await host_write(dut, P.ADDR_B, read_hex(hexdir / 'b.hex'))
  await host_write(dut, P.ADDR_H, read_hex(hexdir / 'h0.hex'))
  x = read_hex(hexdir / 'x.hex')
  h_expect = read_hex(hexdir / 'h_expect.hex')
  expect = lambda t: h_expect[t * B:(t + 1) * B]  # noqa: E731

  # 1-2. step 0 with interference while busy
  await host_write(dut, P.ADDR_X, x[0:B])
  t0 = await pulse_start(dut)
  for _ in range(100):
    await FallingEdge(dut.clk)
  check('busy high during a step', int(dut.busy.value) == 1)
  await host_write(dut, P.ADDR_H, [0x1234])
  await host_write(dut, P.ADDR_W, [(W[0] + 1) & 0xFFFF])
  await pulse_start(dut)  # must be ignored
  c0, pulse_ok = await wait_done(dut, t0)
  cycles.append(c0)
  check('done is a one-cycle pulse, busy low after', pulse_ok)
  check('step 0 takes the regression cycle count (no restart)', c0 == ref_cycles, f'{c0} vs {ref_cycles}')
  h = await host_read(dut, P.ADDR_H, B)
  check('step 0 bit-exact despite writes and start while busy', h == expect(0),
        f'{sum(a != b for a, b in zip(h, expect(0)))} words differ')
  w0 = await host_read(dut, P.ADDR_W, 1)
  check('W[0] write while busy ignored', w0 == [W[0]], f'{w0} vs {W[0]}')

  # 3. step 1
  await host_write(dut, P.ADDR_X, x[B:2 * B])
  t1 = await pulse_start(dut)
  c1, _ = await wait_done(dut, t1)
  cycles.append(c1)
  check('step 1 bit-exact', await host_read(dut, P.ADDR_H, B) == expect(1))

  # 4. step 2 interrupted by reset during the first configuration load, then restarted
  await host_write(dut, P.ADDR_X, x[2 * B:3 * B])
  await pulse_start(dut)
  for _ in range(int(os.environ.get('GB_RESET_AT', '1000'))):
    await FallingEdge(dut.clk)
  dut.rst.value = 1
  await FallingEdge(dut.clk)
  await FallingEdge(dut.clk)
  dut.rst.value = 0
  await FallingEdge(dut.clk)
  check('reset while busy returns to idle', int(dut.busy.value) == 0 and int(dut.done.value) == 0)
  check('h untouched by the interrupted step', await host_read(dut, P.ADDR_H, B) == expect(1))
  t2 = await pulse_start(dut)
  c2, _ = await wait_done(dut, t2)
  cycles.append(c2)
  check('restart after reset reloads the configuration (same cycles)', c2 == ref_cycles, f'{c2} vs {ref_cycles}')
  check('step 2 bit-exact after the restart', await host_read(dut, P.ADDR_H, B) == expect(2))

  # 5. addresses past the host map
  top = (1 << P.ADDR_BITS) - 1
  await host_write(dut, P.ADDR_WORDS, [0x5555])
  await host_write(dut, top, [0x6666])
  r = await host_read(dut, P.ADDR_WORDS, 1) + await host_read(dut, top, 1)
  check('out-of-map reads return 0', r == [0, 0], str(r))
  check('out-of-map writes do not alias into the map', await host_read(dut, P.ADDR_H, B) == expect(2))

  with open(os.environ['GB_RESULT_JSON'], 'w') as f:
    json.dump(dict(checks=checks, cycles=cycles, failures=failures), f, indent=1)
  assert not failures, failures
