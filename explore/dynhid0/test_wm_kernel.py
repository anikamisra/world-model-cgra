"""cocotb test of one mapped Step 7 kernel (driven by explore/dynhid0/run_tb.py).

Shifts the bitstream in through CGRA-ME's configurator, releases the array, and runs until the drain
marker is stored (kernels that store) or for the kernel's iteration count (kernels whose result is on
output pins). An output pin is driven in one context only, so with II contexts it carries its value
every II-th cycle. Every cycle the test compares each pin with its expected final value, per phase
(cycle mod II), and records `settled`: the first cycle from which every pin holds its value in one of
its phases until the end. Writes {stop_cycle, settled, final, cfg_cycles}.
"""
import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge


@cocotb.test()
async def kernel(dut):
  max_cycles = int(os.environ['KTB_MAX_CYCLES'])
  tail = int(os.environ['KTB_TAIL'])
  has_stop = os.environ['KTB_HAS_STOP'] == '1'
  ii = int(os.environ['KTB_II'])
  expect = {int(k): v for k, v in json.loads(os.environ['KTB_EXPECT']).items()}
  cocotb.start_soon(Clock(dut.clk, 10, units='ns').start())
  dut.cfg_reset.value = 1
  dut.cfg_enable.value = 0
  dut.cgra_reset.value = 1
  dut.cgra_enable.value = 0
  dut.dump.value = 0
  dut.stop_addr.value = int(os.environ['KTB_STOP_ADDR'])
  for _ in range(3):
    await RisingEdge(dut.clk)
  dut.cfg_reset.value = 0
  dut.cfg_enable.value = 1
  cfg_cycles = 0
  while True:
    await RisingEdge(dut.clk)
    cfg_cycles += 1
    if dut.cfg_done.value == 1:
      break
    assert cfg_cycles < 10_000_000, 'configurator never finished'
  dut.cfg_enable.value = 0
  await RisingEdge(dut.clk)
  dut.cgra_reset.value = 0
  dut.cgra_enable.value = 1

  def pins():
    v = dut.pins_out.value
    word = int(v) if v.is_resolvable else None
    return {i: (None if word is None else (word >> (32 * i)) & 0xFFFFFFFF) for i in expect}

  stop_cycle = None
  streak = {(i, ph): None for i in expect for ph in range(ii)}      # first cycle of the current matching run
  last = {}
  cycle = 0
  remaining = None
  while cycle < max_cycles:
    await RisingEdge(dut.clk)
    cycle += 1
    if expect:
      now = pins()
      for i in expect:
        key = (i, cycle % ii)
        if now[i] == expect[i]:
          streak[key] = streak[key] or cycle
        else:
          streak[key] = None
          last[key] = now[i]
    if has_stop and stop_cycle is None and dut.stop_seen.value == 1:
      stop_cycle = cycle
      remaining = tail
    if remaining is not None:
      remaining -= 1
      if remaining <= 0:
        break
  per_pin = {i: min((c for (j, _), c in streak.items() if j == i and c is not None), default=None) for i in expect}
  settled = max(per_pin.values()) if expect and all(v is not None for v in per_pin.values()) else None
  final = {i: (expect[i] if per_pin[i] is not None else last.get((i, 0))) for i in expect}
  dut.cgra_enable.value = 0
  await RisingEdge(dut.clk)
  dut.dump.value = 1
  await RisingEdge(dut.clk)
  await RisingEdge(dut.clk)
  with open(os.environ['KTB_RESULT_JSON'], 'w') as f:
    json.dump(dict(stop_cycle=stop_cycle, settled=settled, final={str(k): v for k, v in final.items()},
                   cfg_cycles=cfg_cycles), f)
  assert not has_stop or stop_cycle is not None, f'no store to the drain marker within {max_cycles} cycles'
