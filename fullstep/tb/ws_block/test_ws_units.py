"""cocotb unit tests of the weight-stationary block's datapath units (fullstep/tb/ws_block/run_ws.py).

pwl:  ws_pwl, every Q4.11 input in [-32768, 32767] and the sigmoid inputs' extremes, against
      golden.fixed.tanh_fx (one input per cycle, 4-cycle latency).
gate: ws_gate, random and corner-case accumulators and h, against the tail of golden.fixed.kernel_fx
      (requantize, sigmoid, r * c, tanh, blend), one output per cycle.
Writes {checked, mismatches, first_mismatches} to WS_RESULT_JSON.
"""
import json
import os

import cocotb
import numpy as np
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from golden import fixed
from golden import params as P


def s(v, bits):
  v = int(v) & ((1 << bits) - 1)
  return v - (1 << bits) if v >> (bits - 1) else v


def write_result(checked, mism, first):
  with open(os.environ['WS_RESULT_JSON'], 'w') as f:
    json.dump(dict(checked=checked, mismatches=mism, first_mismatches=first[:8]), f)


@cocotb.test()
async def pwl(dut):
  cocotb.start_soon(Clock(dut.clk, 10, units='ns').start())
  xs = list(range(-32768, 32768)) + [-65535, -40000, 40000, 65535]
  exp = fixed.tanh_fx(np.array(xs, np.int64))
  LAT = 4
  got = []
  for n in range(len(xs) + LAT):
    await FallingEdge(dut.clk)
    if n < len(xs):
      dut.x.value = xs[n] & 0x1FFFF
    if n >= LAT:
      got.append(s(dut.y.value, 16))
  # y sampled at the falling edge of cycle n holds the input applied at cycle n - LAT
  mism = [dict(x=xs[i], got=got[i], expected=int(exp[i])) for i in range(len(xs)) if got[i] != exp[i]]
  write_result(len(xs), len(mism), mism)
  assert not mism, mism[:8]


def gate_ref(acc, h):
  """Tail of golden.fixed.kernel_fx from the accumulators."""
  acc = np.asarray(acc, np.int64)
  h = np.asarray(h, np.int64)
  pre = fixed.sat(fixed.rnd_shift(acc, P.ACC2PRE_SHIFT), P.PRE_BITS)
  r = fixed.sigmoid_fx(pre[:, 0])
  rc = fixed.sat(fixed.rnd_shift(r * pre[:, 1], P.RC_SHIFT), P.PRE_BITS)
  c = fixed.tanh_fx(rc)
  u = fixed.sigmoid_fx(pre[:, 2])
  return fixed.sat(h + fixed.rnd_shift(u * (c - h), P.BLEND_SHIFT), P.H_BITS)


@cocotb.test()
async def gate(dut):
  cocotb.start_soon(Clock(dut.clk, 10, units='ns').start())
  rng = np.random.default_rng(int(os.environ.get('WS_SEED', '0')))
  n = int(os.environ.get('WS_GATE_N', '40000'))
  lo, hi = -(1 << 31), (1 << 31) - 1
  acc = np.concatenate([
      rng.integers(lo, hi, (n // 4, 3), endpoint=True),                       # full 32-bit range
      rng.integers(-(1 << 27), 1 << 27, (n // 4, 3)),                          # |pre| up to 2^14
      rng.integers(-(1 << 25), 1 << 25, (n // 4, 3)),                          # the PWL's interior
      rng.choice(np.array([lo, hi, 0, -1, 1, 4095, 4096, -4096, -4097, (32767 << 13), (32767 << 13) + 4095,
                           (32767 << 13) + 4096, -(32768 << 13), -(32768 << 13) - 4097]), (n - 3 * (n // 4), 3))])
  h = np.concatenate([rng.integers(-32768, 32767, n - 64, endpoint=True),
                      np.array([-32768, 32767, 0, -1] * 16)])
  exp = gate_ref(acc, h)
  hmem = {}
  got = []
  dut.rst.value = 1
  dut.in_valid.value = 0
  dut.in_last.value = 0
  dut.in_j.value = 0
  for _ in range(2):
    await FallingEdge(dut.clk)
  dut.rst.value = 0
  # The h RAM is modeled here: h_rdata during a cycle is hmem[h_raddr of the previous cycle].
  last_raddr = 0
  m = 0
  while len(got) < n:
    await FallingEdge(dut.clk)
    if int(dut.h_we.value):
      got.append(s(dut.h_wdata.value, 16))
    dut.h_rdata.value = hmem.get(last_raddr, 0) & 0xFFFF
    if m < n:
      j = m % 64
      hmem[j] = int(h[m])
      dut.in_valid.value = 1
      dut.in_j.value = j
      dut.acc_r.value = int(acc[m, 0]) & 0xFFFFFFFF
      dut.acc_c.value = int(acc[m, 1]) & 0xFFFFFFFF
      dut.acc_u.value = int(acc[m, 2]) & 0xFFFFFFFF
      last_raddr = j
    else:
      dut.in_valid.value = 0
    m += 1
    assert m < n + 100, 'gate outputs missing'
  mism = [dict(m=i, acc=[int(a) for a in acc[i]], h=int(h[i]), got=got[i], expected=int(exp[i]))
          for i in range(n) if got[i] != exp[i]]
  write_result(n, len(mism), mism)
  assert not mism, mism[:8]
