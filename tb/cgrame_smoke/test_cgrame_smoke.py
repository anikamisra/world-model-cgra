"""cocotb test for the Step 0 CGRA-ME smoke run (microbench/mac on ADRES 4x4).

The array runs CGRA-ME's bundled `mac` kernel,  sum += a[i] * b[i],  with a = word 1 + i and
b = word 9 + i of the RAM in smoke_top.sv. The test:
  1. shifts the generated bitstream into the scan chain with the generated CGRA_configurator,
  2. releases the array and samples the output pin every cycle,
  3. checks that, after a fixed pipeline latency L, the output advances by exactly
     a[k] * b[k] (32-bit wrap) every II cycles for K iterations.
It writes the observed latency and the fill transient to $SMOKE_RESULT_JSON.

Environment: SMOKE_OUT_PIN (io index), SMOKE_II, SMOKE_ITERS, SMOKE_RESULT_JSON, SMOKE_RAM_HEX.
"""
import json
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, RisingEdge

MASK = 0xFFFFFFFF


def load_ram(path):
  return [int(line, 16) for line in open(path) if line.strip()]


def to_signed(v):
  v &= MASK
  return v - (1 << 32) if v & 0x80000000 else v


def fill_transient(first, p0, p_reset):
  """Decompose the first steady-state output: while the pipeline fills, both loads run at the address
  registers' reset value (address 0), so the sum picks up m products ram[0]*ram[0] and counts
  iteration 0 n times."""
  if first is None:
    return None
  for n in range(1, 4):
    for m in range(0, 4):
      if (first - n * p0 - m * p_reset) & MASK == 0:
        return f'iteration 0 counted {n}x, plus {m} product(s) of the reset address'
  return 'other'


@cocotb.test()
async def mac_smoke(dut):
  out_pin = int(os.environ['SMOKE_OUT_PIN'])
  ii = int(os.environ['SMOKE_II'])
  iters = int(os.environ.get('SMOKE_ITERS', '32'))
  ram = load_ram(os.environ['SMOKE_RAM_HEX'])
  a = lambda k: to_signed(ram[1 + k])
  b = lambda k: to_signed(ram[9 + k])

  cocotb.start_soon(Clock(dut.clk, 10, units='ns').start())
  dut.cfg_reset.value = 1
  dut.cfg_enable.value = 0
  dut.cgra_reset.value = 1
  dut.cgra_enable.value = 0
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
    assert cfg_cycles < 1_000_000, 'configurator never finished'
  dut.cfg_enable.value = 0
  await RisingEdge(dut.clk)
  dut.cgra_reset.value = 0
  dut.cgra_enable.value = 1

  pin = getattr(dut, f'io_out{out_pin}')
  samples = []
  for _ in range(ii * (iters + 2) + 40):
    await FallingEdge(dut.clk)
    val = pin.value
    samples.append(to_signed(val.integer) if val.is_resolvable else None)

  def matches(lat):
    for k in range(1, iters):
      cur, prev = lat + k * ii, lat + (k - 1) * ii
      if cur >= len(samples) or samples[cur] is None or samples[prev] is None:
        return False
      if (samples[cur] - samples[prev]) & MASK != (a(k) * b(k)) & MASK:
        return False
    return True

  latency = next((lat for lat in range(0, 40) if matches(lat)), None)
  first = samples[latency] if latency is not None else None
  result = {
      'config_cycles': cfg_cycles,
      'ii': ii,
      'iterations_checked': iters - 1,
      'latency_cycles': latency,
      'first_output': first,
      'a0_times_b0': a(0) * b(0),
      'fill_transient': fill_transient(first, a(0) * b(0), to_signed(ram[0]) ** 2),
      'samples_head': samples[:24],
      'pass': latency is not None,
  }
  with open(os.environ['SMOKE_RESULT_JSON'], 'w') as f:
    json.dump(result, f, indent=2)
  dut._log.info(json.dumps({k: v for k, v in result.items() if k != 'samples_head'}))
  assert latency is not None, f'output never tracked the running sum: {samples[:40]}'
