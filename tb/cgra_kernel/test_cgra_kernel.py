"""cocotb test for one mapped Step 3 kernel (driven by tb/cgra_kernel/run_tb.py).

1. Shift CGRA-ME's generated bitstream into the array's scan chain with the generated
   CGRA_configurator (as in the Step 0 smoke harness).
2. Release the array and count cycles until the first store to the drain-marker address
   (KTB_STOP_ADDR): CGRA-ME has no hardware trip count, so the kernel's padded iteration space
   lets it run past the end harmlessly, and the first drain store marks completion.
3. Run KTB_TAIL more cycles so every in-flight store of the last real iteration lands, stop the
   array and dump the memory (cgra_ram.sv); run_tb.py compares it with the native kernel.
Writes {stop_cycle, cfg_cycles} to KTB_RESULT_JSON.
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
  dut._log.info('configured: %d cycles', cfg_cycles)
  dut.cfg_enable.value = 0
  await RisingEdge(dut.clk)
  dut.cgra_reset.value = 0
  dut.cgra_enable.value = 1
  stop_cycle = None
  for cycle in range(1, max_cycles + 1):
    await RisingEdge(dut.clk)
    if dut.stop_seen.value == 1:
      stop_cycle = cycle
      break
    if cycle % 1000 == 0:
      dut._log.info('running: cycle %d', cycle)
  for _ in range(tail):
    await RisingEdge(dut.clk)
  dut.cgra_enable.value = 0
  await RisingEdge(dut.clk)
  dut.dump.value = 1
  await RisingEdge(dut.clk)
  await RisingEdge(dut.clk)
  with open(os.environ['KTB_RESULT_JSON'], 'w') as f:
    json.dump(dict(stop_cycle=stop_cycle, cfg_cycles=cfg_cycles), f)
  assert stop_cycle is not None, f'no store to the drain marker within {max_cycles} cycles'
