"""Functional testbench for one mapped Step 3 kernel. Runs inside the wmcgra-hw container:
    python3 tb/cgra_kernel/run_tb.py WORKDIR KERNEL II     (called by cgra/map.py)

WORKDIR holds CGRA-ME's outputs for the mapping: rtl/cgrame.v (the array, --gen-verilog) and
testbench.v (the bitstream configurator, --gen-testbench). This script
  1. builds the input memory image for KERNEL from the first committed imagine vector (block 0,
     step 0 of the closed loop) and the expected memory by running the native kernel on it
     (cgra/kernels/native_test.c, bit-exact with golden.fixed per results/step3/native_check.md);
  2. generates kernel_top.sv: configurator -> scan chain (as in the Step 0 smoke harness), the
     array, and cgra_ram.sv behind every memory port (IO inputs tied to 0);
  3. simulates with Verilator (CGRA-ME's don't-care configuration bits pinned to 0) and compares:
       the values in CASES: accumulators (S_g[j+1] - S_g[j]) for gru_mac/gru_mac1, h for the gate
       and blend kernels, the output scratch slot for the other micro-kernels.
  Kernel inputs (function arguments, which CGRA-ME maps to IO pins) are driven with the test
  case's values on the pins mapping.dot assigns them.
Prints one JSON line: pass, kernel_cycles (array cycles from release to the drain marker, minus II),
mismatches, cfg_cycles.
"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

import numpy as np

REPO = pathlib.Path(__file__).resolve().parents[2]
TB = REPO / 'tb' / 'cgra_kernel'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'cgra'))
sys.path.insert(0, str(REPO / 'workload'))
from golden import params as P  # noqa: E402
import native_check  # noqa: E402
import vectorlib  # noqa: E402

RAM_BYTES = 1 << 17
assert P.CGRA_MEM_BYTES + 0x1000 <= RAM_BYTES
U32 = lambda m, a: int.from_bytes(bytes(m[a:a + 4]), 'little')  # noqa: E731
S16 = lambda m, a: int.from_bytes(bytes(m[a:a + 2]), 'little', signed=True)  # noqa: E731


def sum_addr(g, j):
  return P.CGRA_SUM + P.CGRA_SUM_STRIDE * g + 4 * j


def slot(k):
  return P.CGRA_SCR + P.CGRA_SCR_SLOT * k


# Micro-kernel runs (native_test.c micro_step): name -> (kernel, inputs).
MAC1_C = ('gru_mac1', dict(w_base=P.CGRA_W + 2 * P.B - 2, s_base=sum_addr(1, 0)))
PRE = [('gru_pre', dict(s_base=sum_addr(g, 0) - 4, b_base=P.CGRA_BIAS + 2 * P.B * g - 2, o_base=slot(g) - 2))
       for g in range(3)]
ACT_R = ('gru_act', dict(i_base=slot(0) - 2, o_base=slot(3) - 2, sh=1))
ACT_U = ('gru_act', dict(i_base=slot(2) - 2, o_base=slot(4) - 2, sh=1))
ACT_C = ('gru_act', dict(i_base=slot(5) - 2, o_base=slot(6) - 2, sh=0))
FULL = ('gru_mac', {})
ARGS = {'gru_mac1': ['w_base', 's_base'], 'gru_pre': ['s_base', 'b_base', 'o_base'],
        'gru_act': ['i_base', 'o_base', 'sh']}

# Test case per kernel: the run under test, the native runs that produce its input image, the
# first drain store (CGRA-ME has no trip count), and the values compared afterwards.
h_vals = lambda m: [S16(m, P.CGRA_H + 2 * j) for j in range(P.B)]  # noqa: E731
slot_vals = lambda k: (lambda m: [S16(m, slot(k) + 2 * j) for j in range(P.B)])  # noqa: E731
acc_vals = lambda gates: (lambda m: [(U32(m, sum_addr(g, j + 1)) - U32(m, sum_addr(g, j))) & 0xFFFFFFFF  # noqa: E731
                                     for g in gates for j in range(P.B)])
CASES = {
    'gru_mac': dict(run=FULL, chain=[], stop=sum_addr(2, P.B + 1), values=acc_vals(range(3))),
    'gru_gate': dict(run=('gru_gate', {}), chain=[FULL], stop=P.CGRA_H + 2 * P.B, values=h_vals),
    'gru_gate_a': dict(run=('gru_gate_a', {}), chain=[FULL], stop=P.CGRA_U + 2 * P.B,
                       values=lambda m: [S16(m, P.CGRA_RC + 2 * j) for j in range(P.B)]
                       + [S16(m, P.CGRA_U + 2 * j) for j in range(P.B)]),
    'gru_gate_b': dict(run=('gru_gate_b', {}), chain=[FULL, ('gru_gate_a', {})], stop=P.CGRA_H + 2 * P.B,
                       values=h_vals),
    'gru_mac1': dict(run=MAC1_C, chain=[], stop=sum_addr(1, P.B + 1), values=acc_vals([1])),
    'gru_pre': dict(run=PRE[1], chain=[FULL], stop=slot(1) + 2 * P.B, values=slot_vals(1)),
    'gru_act': dict(run=ACT_R, chain=[FULL, PRE[0]], stop=slot(3) + 2 * P.B, values=slot_vals(3)),
    'gru_rc': dict(run=('gru_rc', {}), chain=[FULL, PRE[0], PRE[1], ACT_R], stop=slot(5) + 2 * P.B,
                   values=slot_vals(5)),
    'gru_blend': dict(run=('gru_blend', {}), chain=[FULL, *PRE, ACT_R, ACT_U, ('gru_rc', {}), ACT_C],
                      stop=P.CGRA_H + 2 * P.B, values=h_vals),
}
ITERS = {k: (P.MAC_ITERS if k in ('gru_mac', 'gru_mac1') else P.GATE_ITERS) for k in CASES}


def native_images(kernel, tmp):
  """(input image, expected image) as uint8 arrays of CGRA_MEM_BYTES."""
  exe, _ = native_check.build(tmp)
  core, _ = vectorlib.core_params()
  d = vectorlib.load(vectorlib.files('imagine')[0])
  out, Wq, bq = native_check.expected(d, core)
  mem = native_check.image(Wq[0], bq[0], out['h0q'][0])
  mem[P.CGRA_X:P.CGRA_X + 2 * P.B] = np.asarray(out['xq'][0, 0], '<i2').view(np.uint8)

  def run(step, m):
    name, args = step
    (tmp / 'in.bin').write_bytes(m.tobytes())
    subprocess.run([str(exe), 'kernel', name, str(tmp / 'in.bin'), str(tmp / 'out.bin'),
                    *[str(args[a]) for a in ARGS.get(name, [])]], check=True)
    return np.frombuffer((tmp / 'out.bin').read_bytes(), np.uint8).copy()
  for step in CASES[kernel]['chain']:
    mem = run(step, mem)
  return mem, run(CASES[kernel]['run'], mem)


def results(kernel, m):
  """The values the kernel is responsible for, from a memory image."""
  return CASES[kernel]['values'](m)


CELL_LINE = re.compile(r"^(\s*)((?:1'b[01x],?)+)\s*// (\S+)::(\S+)\s*$")
XBAR_RES_INPUT = 5   # crossbar input index of the PE's RES register (4 neighbour inputs, then ALU, RES)


def dont_care_value(module, cell):
  """Value for a fully don't-care context of a configuration cell (a physical bitstream needs one).

  CGRA-ME marks unused configuration bits 1'bx. Pinning them all to one constant can create
  combinational loops through unused crossbar paths, or enable registers that must hold, so each
  kind of cell gets a value that leaves the unused hardware inert:
    register enables (Reg*, RES*, RegIn/RegOut): 0, hold;     memory write request: 0;
    PE input muxes (Mux<k> in a PE, mux_<dir>): 1, the registered input;
    crossbar output selects (crossbar::Mux<k>): the PE's own RES register, so no unused output
      drives a combinational path;            everything else (op selects, IO and memory muxes): 0.
  """
  if module == 'crossbar' and cell.startswith('Mux'):
    return XBAR_RES_INPUT
  if re.fullmatch(r'Mux\d+config|mux_[NESW]config', cell):
    return 1
  return 0


def fill_dont_cares(text, ii):
  out = []
  for line in text.splitlines():
    m = CELL_LINE.match(line)
    if not m or "1'bx" not in m.group(2):
      out.append(line)
      continue
    bits = re.findall(r"1'b([01x])", m.group(2))
    trailing = m.group(2).rstrip().endswith(',')
    assert len(bits) % ii == 0, line
    w = len(bits) // ii
    v = dont_care_value(m.group(3), m.group(4))
    # Per cell: contexts from last to first, each MSB first (CGRA-ME BitStream.cpp).
    fill = [str((v >> (w - 1 - b)) & 1) for b in range(w)]
    new = []
    for c in range(ii):
      grp = bits[c * w:(c + 1) * w]
      new += fill if all(b == 'x' for b in grp) else [b if b != 'x' else '0' for b in grp]
    out.append(m.group(1) + ','.join(f"1'b{b}" for b in new) + (',' if trailing else '') + ' // '
               + m.group(3) + '::' + m.group(4))
  return '\n'.join(out) + '\n'


def io_inputs(mapping_dot):
  """IO pin -> DFG input op name, from the mapping."""
  return {pin: op for pin, op in re.findall(r'name="(io_\w+)\.IOPin\.io", cycle=\d+, maps_to_op=(\w+)',
                                            mapping_dot.read_text())}


def ports(cgrame_v):
  text = cgrame_v.read_text()
  head = re.search(r'module cgra_U0 \((.*?)\);', text, re.S).group(1)
  decl = re.findall(r'(input|output)\s*(?:\[\d+:\d+\])?\s*(\w+)', head)
  mems = sorted({m.group(1) for _, n in decl if (m := re.match(r'(\w+)_mem_unit_addr_to_ram$', n))},
                key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)])
  ios = [n for d, n in decl if d == 'input' and n.endswith('_IOPin_bidir_in')]
  return mems, ios


def write_top(path, mems, ios, pin_values):
  """pin_values: IO pin module name (e.g. io_top_0) -> 32-bit input value; other inputs are 0."""
  P_ = len(mems)
  conns = [f"    .{io}(32'h{pin_values.get(io[:-len('_IOPin_bidir_in')], 0) & 0xFFFFFFFF:08x})," for io in ios]
  for i, m in enumerate(mems):
    conns += [f'    .{m}_mem_unit_addr_to_ram(addr[{i}]), .{m}_mem_unit_data_in_to_ram(wdata[{i}]),',
              f'    .{m}_mem_unit_data_out_from_ram(rdata[{i}]), .{m}_mem_unit_w_rq_to_ram(wreq[{i}]),']
  conns[-1] = conns[-1].rstrip(',')
  path.write_text('\n'.join([
      '// Generated by tb/cgra_kernel/run_tb.py: CGRA-ME array + configurator + cgra_ram.',
      '`default_nettype none',
      'module kernel_top (',
      '  input  wire clk, input wire cfg_reset, input wire cfg_enable, output wire cfg_done,',
      '  input  wire cgra_reset, input wire cgra_enable, input wire dump,',
      '  input  wire [31:0] stop_addr, output wire stop_seen',
      ');',
      '  wire cfg_bit;',
      '  CGRA_configurator configurator (.clock(clk), .enable(cfg_enable), .sync_reset(cfg_reset),',
      '                                 .bitstream(cfg_bit), .done(cfg_done));',
      '  // The chain sees exactly TOTAL_NUM_BITS+1 edges (see tb/cgrame_smoke/smoke_top.sv).',
      '  reg cfg_shift = 1\'b0;',
      '  always @(negedge clk) cfg_shift <= cfg_enable & ~cfg_done & ~cfg_reset;',
      '  wire config_clock = clk & cfg_shift;',
      f'  wire [{P_ - 1}:0][31:0] addr, wdata, rdata;',
      f'  wire [{P_ - 1}:0] wreq;',
      f'  cgra_ram #(.PORTS({P_}), .BYTES({RAM_BYTES}), .SUM_LO(32\'h{P.CGRA_SUM:x}),',
      f'             .SUM_HI(32\'h{P.CGRA_SUM + 3 * P.CGRA_SUM_STRIDE:x})) ram (',
      '    .clk(clk), .addr(addr), .wdata(wdata), .wreq(wreq), .rdata(rdata),',
      '    .stop_addr(stop_addr), .stop_seen(stop_seen), .dump(dump));',
      '  cgra_U0 cgra (',
      '    .CGRA_Clock(clk), .CGRA_Enable(cgra_enable), .CGRA_Reset(cgra_reset),',
      '    .ConfigIn(cfg_bit), .ConfigOut(), .Config_Clock(config_clock), .Config_Reset(cfg_reset),',
      *conns,
      '  );',
      'endmodule',
      '`default_nettype wire', '']))


def main():
  work, kernel, ii = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
  sim = work / 'sim'
  if sim.exists():
    shutil.rmtree(sim)
  sim.mkdir()
  mem_in, mem_exp = native_images(kernel, sim)
  full = np.full(RAM_BYTES, native_check.PAD_PATTERN, np.uint8)
  full[:mem_in.size] = mem_in
  (sim / 'ram_init.hex').write_text(''.join(f'{b:02x}\n' for b in full))
  mems, ios = ports(work / 'rtl' / 'cgrame.v')
  run_args = CASES[kernel]['run'][1]
  pins = io_inputs(work / 'mapping.dot')
  unknown = [op for op in pins.values() if op not in run_args]
  assert not unknown, f'mapping has inputs the test case does not set: {unknown}'
  write_top(sim / 'kernel_top.sv', mems, ios, {pin: run_args[op] for pin, op in pins.items()})
  dc = os.environ.get('KTB_DC', 'role')
  tbv = (work / 'testbench.v').read_text()
  (sim / 'configurator.v').write_text(fill_dont_cares(tbv, ii) if dc == 'role' else tbv.replace("1'bx", f"1'b{dc}"))
  from cocotb.runner import get_results, get_runner
  runner = get_runner('verilator')
  runner.build(sources=[work / 'rtl' / 'cgrame.v', sim / 'configurator.v', TB / 'cgra_ram.sv', sim / 'kernel_top.sv'],
               hdl_toplevel='kernel_top', build_dir=sim, always=True, timescale=('1ns', '1ps'),
               build_args=['-Wno-fatal', '-Wno-lint', '-Wno-style', '-Wno-MULTIDRIVEN'])
  res_json = sim / 'result.json'
  xml = runner.test(hdl_toplevel='kernel_top', test_module='test_cgra_kernel', build_dir=sim, test_dir=sim,
                    plusargs=[f'+INIT_HEX={sim / "ram_init.hex"}', f'+DUMP_HEX={sim / "ram_dump.hex"}'],
                    extra_env={'KTB_STOP_ADDR': str(CASES[kernel]['stop']), 'KTB_TAIL': str(8 * ii + 64),
                               'KTB_MAX_CYCLES': str(ITERS[kernel] * ii + 4000),
                               'KTB_RESULT_JSON': str(res_json), 'PYTHONPATH': str(TB)})
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {}
  dump = sim / 'ram_dump.hex'
  mismatches = None
  if dump.is_file():
    got = np.array([int(l, 16) for l in dump.read_text().split() if not l.startswith('//')], np.uint8)
    a, b = results(kernel, got), results(kernel, mem_exp)
    mismatches = sum(x != y for x, y in zip(a, b))
  ok = ntests == 1 and nfail == 0 and mismatches == 0
  stop = detail.get('stop_cycle')
  print(json.dumps(dict(pass_=ok, mismatches=mismatches, checked=len(results(kernel, mem_exp)),
                        kernel_cycles=(stop - ii) if stop else None, cfg_cycles=detail.get('cfg_cycles'),
                        ports=len(mems))).replace('"pass_"', '"pass"'))
  return 0


if __name__ == '__main__':
  sys.exit(main())
