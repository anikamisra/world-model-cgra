"""Functional testbench of one mapped multiwm kernel: CGRA-ME's generated RTL against the kernel's C.

    python3 multiwm/cgra/run_tb.py WORKDIR KERNEL II        (called by multiwm/cgra/explore.py --tb)

WORKDIR holds CGRA-ME's outputs for the mapping (rtl/cgrame.v, testbench.v, mapping.dot, graph.dot).
  1. A memory image with random operands is built for the kernel (CASES), and the natively compiled
     kernel (kernels/wm_native.c, the same C that was mapped) gives the expected memory and outputs.
  2. kernel_top.sv wires the bitstream configurator, the array and main's RAM model
     (tb/cgra_kernel/cgra_ram.sv) together; the kernel's inputs are driven on the IO pins the mapping
     assigned them, and every IO pin's output is visible to the test.
  3. Verilator simulates it (test_wm_kernel.py). Compared: the memory regions the kernel writes and
     the values on its output pins.
Kernel cycles = array cycles from release until the result is complete: the first cycle from which
every output pin holds its final value, and for kernels that store, the first drain store (minus II),
as in main's tb/cgra_kernel. The helpers ports() and hold_config_in_reset() follow that testbench.
Prints one JSON line: pass, kernel_cycles, cfg_cycles, mismatches, checked.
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
HERE = REPO / 'multiwm' / 'cgra'
RAM_BYTES = 1 << 17
ACC_LO, ACC_HI = 0x10000, 0x18000          # 32-bit words; everything else is 16 bit
R = lambda i: 0x1000 + 0x2000 * i           # 16-bit regions of 8 KiB; [0, 0x1000) stays zero  # noqa: E731
A = lambda i: ACC_LO + 0x2000 * i           # 32-bit regions  # noqa: E731


def put16(mem, addr, vals, stride=2):
  for i, v in enumerate(np.asarray(vals).tolist()):
    mem[addr + stride * i:addr + stride * i + 2] = np.array([v], '<i2').view(np.uint8)


def put32(mem, addr, vals):
  for i, v in enumerate(np.asarray(vals).tolist()):
    mem[addr + 4 * i:addr + 4 * i + 4] = np.array([v], '<i4').view(np.uint8)


def table(fn):
  """512 segments of 128 over the 16-bit range: (value, slope) so that value + rnd(slope * off >> 7) fits."""
  x = (np.arange(513) * 128 - 32768) / 2048.0          # Q4.11 segment starts
  y = np.clip(np.round(fn(x) * 32767), -32768, 32767).astype(np.int64)
  return np.stack([y[:-1], y[1:] - y[:-1]], 1).reshape(-1)


def case_mac(kernel, rng):
  u = int(kernel[len('wm_mac'):])
  k, s = 96, 1 << max(3, (2 * u - 1).bit_length())
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + s, rng.integers(-32768, 32768, k), s)                 # x[1..k]; x[0] and the tail are 0
  for j in range(u):
    put16(mem, R(2) + 2 * j, rng.integers(-32768, 32768, k + 8), s)       # weights, garbage under the dummy too
  return dict(mem=mem, n=k + 1, args=dict(x_base=R(0), w_base=R(2)), order=['x_base', 'w_base'],
              outs=[f's{j}' for j in range(u)], regions=[], stop=None)


def case_pre(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put32(mem, A(0) + 4, rng.integers(-(1 << 27), 1 << 27, n))
  put16(mem, R(0) + 2, rng.integers(-32768, 32768, n))
  return dict(mem=mem, n=n + 1, args=dict(a_base=A(0), b_base=R(0), o_base=R(1)), order=['a_base', 'b_base', 'o_base'],
              outs=['ss', 'sm'], regions=[(R(1) + 2, 2 * n)], stop=R(1) + 2 * (n + 1))


def case_normact(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 2, rng.integers(-6000, 6000, n))
  put16(mem, R(1) + 2, rng.integers(4096, 12288, n))                      # learned scale, Q2.13
  put16(mem, R(3), table(lambda x: 1 / (1 + np.exp(-x))))                 # sigmoid gate: SiLU
  return dict(mem=mem, n=n + 1, args=dict(i_base=R(0), g_base=R(1), o_base=R(2), t_base=R(3), neg_mean=-37, inv=5000),
              order=['i_base', 'g_base', 'o_base', 't_base', 'neg_mean', 'inv'], outs=[],
              regions=[(R(2) + 2, 2 * n)], stop=R(2) + 2 * (n + 1))


def case_pwl(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 2, rng.integers(-32768, 32768, n))
  put16(mem, R(2), table(np.tanh))
  return dict(mem=mem, n=n + 1, args=dict(i_base=R(0), o_base=R(1), t_base=R(2), c=-1234),
              order=['i_base', 'o_base', 't_base', 'c'], outs=[], regions=[(R(1) + 2, 2 * n)], stop=R(1) + 2 * (n + 1))


def case_cumsum(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 2, rng.integers(0, 32768, n))
  return dict(mem=mem, n=n + 1, args=dict(i_base=R(0), c_base=A(0)), order=['i_base', 'c_base'], outs=[],
              regions=[(A(0) + 4, 4 * n)], stop=A(0) + 4 * (n + 1))


def case_count(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put32(mem, A(0) + 4, rng.integers(1, 1 << 20, n))                       # positive; dummy and tail stay 0
  return dict(mem=mem, n=n + 1, args=dict(i_base=A(0), tm1=(1 << 19) - 1), order=['i_base', 'tm1'], outs=['cnt'],
              regions=[], stop=None)


def case_mul(kernel, rng):
  n = 64
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 2, rng.integers(-32768, 32768, n))
  put16(mem, R(1) + 2, rng.integers(-32768, 32768, n))
  return dict(mem=mem, n=n + 1, args=dict(a_base=R(0), b_base=R(1), o_base=R(2)), order=['a_base', 'b_base', 'o_base'],
              outs=[], regions=[(R(2) + 2, 2 * n)], stop=R(2) + 2 * (n + 1))


def case_gmax(kernel, rng):
  g = int(kernel[len('wm_gmax'):])
  groups, s = 16, 1 << (2 * g - 1).bit_length()
  mem = np.zeros(RAM_BYTES, np.uint8)
  for i in range(g):
    put16(mem, R(0) + s + 2 * i, rng.integers(-16000, 16000, groups), s)
  return dict(mem=mem, n=groups + 1, args=dict(i_base=R(0), o_base=R(1)), order=['i_base', 'o_base'], outs=[],
              regions=[(R(1) + s * (k + 1), 2 * g) for k in range(groups)], stop=R(1) + s * (groups + 1))


def case_max2(kernel, rng):
  n = 64                                                                  # pairs; pair 0 is the zero dummy
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 4, rng.integers(-32768, 32768, 2 * n))
  return dict(mem=mem, n=n + 1, args=dict(i_base=R(0), o_base=R(1)), order=['i_base', 'o_base'], outs=[],
              regions=[(R(1) + 2, 2 * n)], stop=R(1) + 2 * (n + 1))


def case_gsub(kernel, rng):
  g, n = 3, 64                                                            # groups of 8; group 0 is the zero dummy
  mem = np.zeros(RAM_BYTES, np.uint8)
  put16(mem, R(0) + 2 * (1 << g), rng.integers(-16000, 16000, n))
  put16(mem, R(1) + 2, rng.integers(-16000, 16000, n >> g))
  first = 1 << g
  return dict(mem=mem, n=n + first, args=dict(i_base=R(0), m_base=R(1), o_base=R(2), g=g),
              order=['i_base', 'm_base', 'o_base', 'g'], outs=[], regions=[(R(2) + 2 * first, 2 * n)],
              stop=R(2) + 2 * (n + first))


CASES = dict(max2=case_max2, gsub=case_gsub, mac=case_mac, pre=case_pre, normact=case_normact, pwl=case_pwl, cumsum=case_cumsum, count=case_count,
             mul=case_mul, gmax=case_gmax)


def native(tmp):
  exe = tmp / 'wm_native'
  subprocess.run(['gcc', '-O1', '-I', str(HERE / 'kernels'), '-I', str(REPO / 'cgra' / 'kernels'), '-o', str(exe),
                  str(HERE / 'kernels' / 'wm_native.c')], check=True)
  return exe


def expected(exe, kernel, case, tmp):
  (tmp / 'in.bin').write_bytes(case['mem'].tobytes())
  r = subprocess.run([str(exe), kernel, str(tmp / 'in.bin'), str(tmp / 'out.bin'), str(case['n']),
                      *[str(case['args'][a]) for a in case['order']]], check=True, capture_output=True, text=True)
  outs = [int(v) for v in r.stdout.split()][:len(case['outs'])]
  return np.frombuffer((tmp / 'out.bin').read_bytes(), np.uint8).copy(), outs


def pin_ops(mapping_dot):
  """IO pin -> DFG op mapped on it."""
  return {pin: op for pin, op in re.findall(r'name="(io_\w+)\.IOPin\.io", cycle=\d+, maps_to_op=(\w+)',
                                            mapping_dot.read_text())}


def output_vars(graph_dot):
  """DFG output op -> C variable: the op that feeds the output also feeds the variable's phi."""
  text = graph_dot.read_text()
  edges = re.findall(r'^\s*"?([\w.]+)"?\s*->\s*"?([\w.]+)"?', text, re.M)
  phi = {src: dst.split('.')[0] for src, dst in edges if dst.endswith('phi')}
  return {dst: phi[src] for src, dst in edges if dst.endswith('output') and src in phi}


def ports(cgrame_v):
  text = cgrame_v.read_text()
  head = re.search(r'module cgra_U0 \((.*?)\);', text, re.S).group(1)
  decl = re.findall(r'(input|output)\s*(?:\[\d+:\d+\])?\s*(\w+)', head)
  mems = sorted({m.group(1) for _, n in decl if (m := re.match(r'(\w+)_mem_unit_addr_to_ram$', n))},
                key=lambda s: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', s)])
  ios = sorted(n[:-len('_IOPin_bidir_in')] for d, n in decl if d == 'input' and n.endswith('_IOPin_bidir_in'))
  return mems, ios


def write_top(path, mems, ios, pin_values):
  np_, ni = len(mems), len(ios)
  conns = []
  for i, io in enumerate(ios):
    conns += [f"    .{io}_IOPin_bidir_in(32'h{pin_values.get(io, 0) & 0xFFFFFFFF:08x}), "
              f'.{io}_IOPin_bidir_out(pins_out[{i}]),']
  for i, m in enumerate(mems):
    conns += [f'    .{m}_mem_unit_addr_to_ram(addr[{i}]), .{m}_mem_unit_data_in_to_ram(wdata[{i}]),',
              f'    .{m}_mem_unit_data_out_from_ram(rdata[{i}]), .{m}_mem_unit_w_rq_to_ram(wreq[{i}]),']
  conns[-1] = conns[-1].rstrip(',')
  path.write_text('\n'.join([
      '// Generated by multiwm/cgra/run_tb.py: CGRA-ME array + configurator + cgra_ram.',
      '`default_nettype none',
      'module kernel_top (',
      '  input  wire clk, input wire cfg_reset, input wire cfg_enable, output wire cfg_done,',
      '  input  wire cgra_reset, input wire cgra_enable, input wire dump,',
      f'  input  wire [31:0] stop_addr, output wire stop_seen, output wire [{ni - 1}:0][31:0] pins_out',
      ');',
      '  wire cfg_bit;',
      '  CGRA_configurator configurator (.clock(clk), .enable(cfg_enable), .sync_reset(cfg_reset),',
      '                                 .bitstream(cfg_bit), .done(cfg_done));',
      "  reg cfg_shift = 1'b0;",
      '  always @(negedge clk) cfg_shift <= cfg_enable & ~cfg_done & ~cfg_reset;',
      '  wire config_clock = clk & cfg_shift;',
      f'  wire [{np_ - 1}:0][31:0] addr, wdata, rdata;',
      f'  wire [{np_ - 1}:0] wreq;',
      f"  cgra_ram #(.PORTS({np_}), .BYTES({RAM_BYTES}), .SUM_LO(32'h{ACC_LO:x}), .SUM_HI(32'h{ACC_HI:x})) ram (",
      '    .clk(clk), .en(cgra_enable & ~cgra_reset), .addr(addr), .wdata(wdata), .wreq(wreq), .rdata(rdata),',
      '    .stop_addr(stop_addr), .stop_seen(stop_seen), .dump(dump));',
      '  cgra_U0 cgra (',
      '    .CGRA_Clock(clk), .CGRA_Enable(cgra_enable), .CGRA_Reset(cgra_reset),',
      '    .ConfigIn(cfg_bit), .ConfigOut(), .Config_Clock(config_clock), .Config_Reset(cfg_reset),',
      *conns,
      '  );',
      'endmodule',
      '`default_nettype wire', '']))


CFG_SELECT = re.compile(r'assign select = (config_reg\[[^\]]+\]);')


def hold_config_in_reset(rtl):
  """Configuration cells output 0 while the array is in reset (tb/cgra_kernel/run_tb.py explains why)."""
  out, n = CFG_SELECT.subn(r"assign select = CGRA_Reset ? {size{1'b0}} : \1;", rtl)
  assert n == len(re.findall(r'^module cgrame_configcell_', rtl, re.M)) and n > 0
  return out


def main():
  work, case_name, ii = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
  kernel = re.sub(r'_x$', '', work.name.split('__')[0])
  sim = work / 'sim'
  if sim.exists():
    shutil.rmtree(sim)
  sim.mkdir()
  case = CASES[case_name](kernel, np.random.default_rng(573))
  mem_exp, outs_exp = expected(native(sim), kernel, case, sim)
  (sim / 'ram_init.hex').write_text(''.join(f'{b:02x}\n' for b in case['mem']))
  mems, ios = ports(work / 'rtl' / 'cgrame.v')
  pins = pin_ops(work / 'mapping.dot')
  ovar = output_vars(work / 'graph.dot')
  unknown = [op for op in pins.values() if op not in case['args'] and op not in ovar]
  assert not unknown, f'pins carry ops the test case does not know: {unknown}'
  write_top(sim / 'kernel_top.sv', mems, ios, {p: case['args'][op] for p, op in pins.items() if op in case['args']})
  expect = {ios.index(p): outs_exp[case['outs'].index(ovar[op])] for p, op in pins.items() if op in ovar}
  assert len(expect) == len(case['outs']), f'outputs on pins {sorted(expect)}, expected {case["outs"]}'
  (sim / 'configurator.v').write_text((work / 'testbench.v').read_text().replace("1'bx", "1'b0"))
  (sim / 'cgrame_sim.v').write_text(hold_config_in_reset((work / 'rtl' / 'cgrame.v').read_text()))
  from cocotb.runner import get_results, get_runner
  runner = get_runner('verilator')
  runner.build(sources=[sim / 'cgrame_sim.v', sim / 'configurator.v', REPO / 'tb' / 'cgra_kernel' / 'cgra_ram.sv',
                        sim / 'kernel_top.sv'],
               hdl_toplevel='kernel_top', build_dir=sim, always=True, timescale=('1ns', '1ps'),
               build_args=['-Wno-fatal', '-Wno-lint', '-Wno-style', '-Wno-MULTIDRIVEN'])
  res_json = sim / 'result.json'
  xml = runner.test(hdl_toplevel='kernel_top', test_module='test_wm_kernel', build_dir=sim, test_dir=sim,
                    plusargs=[f'+INIT_HEX={sim / "ram_init.hex"}', f'+DUMP_HEX={sim / "ram_dump.hex"}'],
                    extra_env={'KTB_STOP_ADDR': str(case['stop'] if case['stop'] is not None else 0xFFFFFFFF),
                               'KTB_HAS_STOP': str(int(case['stop'] is not None)), 'KTB_II': str(ii), 'KTB_TAIL': str(8 * ii + 64),
                               'KTB_MAX_CYCLES': str(case['n'] * ii + (400 if case['stop'] is not None else 64)), 'KTB_EXPECT': json.dumps(expect),
                               'KTB_RESULT_JSON': str(res_json), 'PYTHONPATH': str(HERE)})
  ntests, nfail = get_results(xml)
  d = json.loads(res_json.read_text()) if res_json.is_file() else {}
  got = np.array([int(v, 16) for v in (sim / 'ram_dump.hex').read_text().split() if not v.startswith('//')], np.uint8)
  mism = sum(int(np.count_nonzero(got[a:a + n] != mem_exp[a:a + n])) for a, n in case['regions'])
  mism += sum(d.get('final', {}).get(str(i)) != v for i, v in expect.items())
  cyc = [c for c in ([d.get('stop_cycle') - ii] if case['stop'] is not None and d.get('stop_cycle') else [])
         + ([d.get('settled')] if expect else []) if c is not None]
  ok = ntests == 1 and nfail == 0 and mism == 0 and len(cyc) == (case['stop'] is not None) + bool(expect)
  print(json.dumps({'pass': ok, 'mismatches': mism, 'checked': sum(n for _, n in case['regions']) + len(expect),
                    'kernel_cycles': max(cyc) if cyc else None, 'iterations': case['n'],
                    'cfg_cycles': d.get('cfg_cycles'), 'ports': len(mems), 'io': len(ios)}))
  return 0


if __name__ == '__main__':
  sys.exit(main())
