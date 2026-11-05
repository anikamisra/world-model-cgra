"""cocotb test of rtl/gru_block.sv (tb/gru_block/run_smoke.py, run_regression.py), following the §3.4 protocol.

Loads the tanh table, W, b and h0 through the host port once; then for each step writes x, pulses
start, waits for done and reads h, comparing every word with h_expect. The host port is driven and
sampled on falling clock edges (inputs settle before the rising edge; registered outputs are stable).
Writes {checked, mismatches, cycles (start to done, per step), first_mismatches} to GB_RESULT_JSON.
"""
import json
import os
from pathlib import Path

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge, with_timeout
from cocotb.utils import get_sim_time

from golden import params as P

PERIOD_NS = 10


def read_hex(path):
  return [int(l, 16) for l in Path(path).read_text().split()]


async def host_write(dut, base, words):
  for i, w in enumerate(words):
    await FallingEdge(dut.clk)
    dut.host_addr.value = base + i
    dut.host_wdata.value = w
    dut.host_we.value = 1
  await FallingEdge(dut.clk)
  dut.host_we.value = 0


async def host_read(dut, base, n):
  out = []
  for i in range(n):
    await FallingEdge(dut.clk)
    dut.host_addr.value = base + i
    await FallingEdge(dut.clk)  # the rising edge in between registered the read
    out.append(int(dut.host_rdata.value))
  return out


@cocotb.test()
async def gru_step(dut):
  hexdir = Path(os.environ['GB_HEX'])
  steps = int(os.environ['GB_STEPS'])
  B = P.B
  if os.environ.get('GB_SV_CLOCK') != '1':  # gru_block_tb.sv generates its own clock
    cocotb.start_soon(Clock(dut.clk, PERIOD_NS, units='ns').start())
  dut.rst.value = 1
  dut.start.value = 0
  dut.host_we.value = 0
  dut.host_addr.value = 0
  dut.host_wdata.value = 0
  for _ in range(3):
    await FallingEdge(dut.clk)
  dut.rst.value = 0

  await host_write(dut, P.ADDR_TANH, read_hex(os.environ['GB_TANH']))
  await host_write(dut, P.ADDR_W, read_hex(hexdir / 'W.hex'))
  await host_write(dut, P.ADDR_B, read_hex(hexdir / 'b.hex'))
  await host_write(dut, P.ADDR_H, read_hex(hexdir / 'h0.hex'))
  x = read_hex(hexdir / 'x.hex')
  h_expect = read_hex(hexdir / 'h_expect.hex')
  assert len(x) >= steps * B and len(h_expect) >= steps * B, \
      f'{steps} steps need {steps * B} words: x.hex has {len(x)}, h_expect.hex {len(h_expect)}'

  cycles, mismatches, first, checked = [], 0, [], 0
  for t in range(steps):
    await host_write(dut, P.ADDR_X, x[t * B:(t + 1) * B])
    await FallingEdge(dut.clk)
    assert int(dut.busy.value) == 0
    dut.start.value = 1
    await RisingEdge(dut.clk)
    t0 = get_sim_time(units='ns')  # the edge that accepts start
    await FallingEdge(dut.clk)
    dut.start.value = 0
    await with_timeout(RisingEdge(dut.done), 2_000_000, 'us')
    cycles.append(round((get_sim_time(units='ns') - t0) / PERIOD_NS))
    h = await host_read(dut, P.ADDR_H, B)
    assert len(h) == B
    checked += B
    for i, (got, exp) in enumerate(zip(h, h_expect[t * B:(t + 1) * B])):
      if got != exp:
        mismatches += 1
        if len(first) < 8:
          first.append(dict(step=t, i=i, got=got, expected=exp))
  with open(os.environ['GB_RESULT_JSON'], 'w') as f:
    json.dump(dict(checked=checked, mismatches=mismatches, cycles=cycles, first_mismatches=first), f)
  assert mismatches == 0, f'{mismatches} h words differ from h_expect: {first}'
