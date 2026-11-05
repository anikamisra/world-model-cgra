"""Generate each array's CGRA RTL for the GRU block (spec §6 Step 4) into rtl/generated/<arch>/.

Runs inside the wmcgra-hw container:
  scripts/hw.sh python3 rtl/gen_rtl.py [--arch A ...] [--reuse-work] [--workers N] [--check]

For every array with a schedule in cgra/mappings.yaml (cgra/schedule.py expands it into runs):
  1. Each kernel of the schedule is mapped with its listed job (cgra/map.py: same DFG, mapper, seed
     and II as results/step3/mapping.csv), and CGRA-ME generates the array Verilog and the bitstream
     (--gen-verilog, --gen-testbench). --reuse-work takes existing work directories instead.
  2. One physical array per architecture: CGRA-ME's Verilog generated with CONTEXTS = the largest II
     of the schedule. CGRA-ME's context counters wrap at the ContextsUsed configuration cell, so a
     kernel mapped at II = k runs on the CONTEXTS-context array with ContextsUsed = k - 1. Its
     bitstream is re-packed cell by cell to the CONTEXTS-context scan chain: each cell's k contexts
     are kept and contexts k..CONTEXTS-1 are zero; ContextsUsed (absent from II-1 bitstreams) is
     set to k - 1. Don't-care bits are 0 (Step 3 testbench rule, spec §10).
  3. Writes, per array:
       cgrame.v             CGRA-ME's array Verilog (module cgra_U0), unmodified;
       gru_array.sv         `gru_array`: cgra_U0 with its memory ports and IO pins as vectors;
       gru_cgra_cfg_pkg.sv  `gru_cgra_cfg_pkg`: the bitstreams (scan-chain order) and the run table
                            (kernel, IO-pin values, drain-marker address, tail cycles per run);
       manifest.json        kernels, II, source mapping job and bitstream SHA256s.

Scan-chain order: CGRA-ME's configurator shifts its storage array in order after one leading pad
bit (tb/cgrame_smoke), so CFG bit i of a kernel is the i-th bit shifted into ConfigIn.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'cgra'))
sys.path.insert(0, str(REPO / 'tb' / 'cgra_kernel'))
import map as cgramap  # noqa: E402  (cgra/map.py)
import schedule  # noqa: E402
from run_tb import io_inputs, ports  # noqa: E402

OUT = REPO / 'rtl' / 'generated'
CONTEXTS_USED = 'CGRA::ContextsUsed'


def tail_cycles(ii):
  """Cycles the array keeps running after the drain marker (Step 3 testbench: 8 II + 64)."""
  return 8 * ii + 64


def parse_configurator(testbench_v):
  """CGRA-ME's CGRA_configurator -> [(cell name, ['0'|'1'|'x', ...])] in shift order."""
  text = testbench_v.read_text()
  body = text[text.index('storage = {'):text.index('};')]
  cells = [(m.group(2), re.findall(r"1'b([01x])", m.group(1)))
           for m in re.finditer(r"((?:\s*1'b[01x],?)+)\s*//\s*(\S+)", body)]
  total = int(re.search(r'TOTAL_NUM_BITS = (\d+)', text).group(1))
  assert sum(len(b) for _, b in cells) == total - 1, f'{testbench_v}: cells do not add up to TOTAL_NUM_BITS - 1'
  return cells


def repack(cells, ii, layout, contexts):
  """A kernel's bitstream (cells at `ii` contexts) on the `contexts`-context array of `layout`."""
  src = iter([c for c in cells if c[0] != CONTEXTS_USED])
  bits = []
  for name, nbits in layout:
    if name == CONTEXTS_USED:
      bits += [((ii - 1) >> i) & 1 for i in range(nbits)]  # LSB first, as CGRA-ME writes it
      continue
    sname, sbits = next(src)
    assert sname == name, f'cell order differs: {sname} vs {name}'
    assert nbits % contexts == 0 and len(sbits) % ii == 0 and nbits // contexts == len(sbits) // ii, \
        f'{name}: {len(sbits)} bits at II {ii} vs {nbits} at {contexts} contexts'
    # A cell lists its highest context first; contexts ii..contexts-1 are never selected.
    bits += [0] * (nbits // contexts * (contexts - ii)) + [1 if b == '1' else 0 for b in sbits]
  assert next(src, None) is None, 'bitstream has cells the array lacks'
  return bits


def sv_bits(bits):
  """Bit list (index 0 = LSB) -> SystemVerilog sized hex literal."""
  value = sum(b << i for i, b in enumerate(bits))
  return f"{len(bits)}'h{value:0{(len(bits) + 3) // 4}x}"


def jobs_for(specs, arch):
  kernels = list(dict.fromkeys(schedule.expand(specs['schedules'][arch])))
  jobs = {}
  for j in specs['jobs']:
    if j['arch'] == arch and j['kernel'] in kernels and j['mapper'] == 'ClusteredMapper':
      assert j['kernel'] not in jobs, f'two listed jobs for {j["kernel"]} on {arch}'
      jobs[j['kernel']] = j
  missing = [k for k in kernels if k not in jobs]
  assert not missing, f'{arch}: no listed ClusteredMapper job for {missing}'
  return kernels, jobs


def ensure_mapped(jobs, specs, reuse, workers):
  todo = [j for j in jobs if not (reuse and (cgramap.WORK / cgramap.job_id(j) / 'testbench.v').is_file())]
  for k in sorted({j['kernel'] for j in todo}):
    cgramap.make_dfg(k, specs['kernels'][k], cgramap.WORK / 'dfg' / k / 'graph_loop.dot')
  rows = cgramap.run_jobs(todo, specs, workers)
  bad = [r for r in rows if r['status'] != 'mapped']
  assert not bad, f'mapping failed: {bad}'


def generate(arch, specs, root=OUT):
  kernels, jobs = jobs_for(specs, arch)
  work = {k: cgramap.WORK / cgramap.job_id(jobs[k]) for k in kernels}
  ii = {k: int(jobs[k]['ii']) for k in kernels}
  contexts = max(ii.values())
  ref = next(k for k in kernels if ii[k] == contexts)
  layout = [(name, len(b)) for name, b in parse_configurator(work[ref] / 'testbench.v')]
  cfg = [repack(parse_configurator(work[k] / 'testbench.v'), ii[k], layout, contexts) for k in kernels]
  cfg_bits = len(cfg[0])
  mems, ios = ports(work[ref] / 'rtl' / 'cgrame.v')
  pins = [io[:-len('_IOPin_bidir_in')] for io in ios]
  pin_of = {k: io_inputs(work[k] / 'mapping.dot') for k in kernels}  # pin -> input name

  runs = schedule.runs(specs['schedules'][arch])
  # Dummy iterations and drain tails store outside a run's outputs (at II 1 past the end of its scratch
  # slot): no later run may read such bytes before they are rewritten.
  schedule.check_drain_tails(runs, ii, tail_cycles)
  table = []
  for r in runs:
    k = r['kernel']
    unknown = [op for op in pin_of[k].values() if op not in r['args']]
    assert not unknown, f'{arch} {k}: mapping has inputs the schedule does not set: {unknown}'
    unmapped = [a for a in r['args'] if a not in pin_of[k].values()]
    assert not unmapped, f'{arch} {k}: schedule sets inputs the mapping does not have: {unmapped}'
    table.append(dict(kernel=kernels.index(k), io=[r['args'].get(pin_of[k].get(p), 0) for p in pins],
                      drain=r['drain'], tail=tail_cycles(ii[k])))

  out = root / arch
  if out.exists():
    shutil.rmtree(out)
  out.mkdir(parents=True)
  shutil.copy(work[ref] / 'rtl' / 'cgrame.v', out / 'cgrame.v')
  write_array(out / 'gru_array.sv', arch, mems, ios)
  write_pkg(out / 'gru_cgra_cfg_pkg.sv', arch, contexts, cfg, kernels, ii, mems, pins, table)
  manifest = dict(
      arch=arch, arch_opts=f"{specs['archs'][arch]['id']} {specs['archs'][arch]['opts']}", contexts=contexts,
      cfg_bits=cfg_bits, cgrame_v_from=cgramap.job_id(jobs[ref]),
      kernels=[dict(kernel=k, ii=ii[k], job=cgramap.job_id(jobs[k]), cfg_sha256=hashlib.sha256(
          bytes(cfg[i])).hexdigest()) for i, k in enumerate(kernels)],
      runs=[dict(kernel=r['kernel'], args=r['args'], drain=r['drain'], tail=t['tail'])
            for r, t in zip(runs, table)],
      memory_ports=mems, io_pins=pins)
  (out / 'manifest.json').write_text(json.dumps(manifest, indent=1) + '\n')
  print(f'{arch}: {len(kernels)} kernels, {len(runs)} runs, {contexts} contexts, {cfg_bits}-bit chain, '
        f'{len(mems)} memory ports, {len(pins)} IO pins')


def write_array(path, arch, mems, ios):
  conns = ['    .CGRA_Clock(clk), .CGRA_Reset(cgra_reset), .CGRA_Enable(cgra_enable),',
           '    .Config_Clock(cfg_clk), .Config_Reset(cfg_reset), .ConfigIn(cfg_in), .ConfigOut(cfg_out),']
  for i, io in enumerate(ios):
    stem = io[:-len('_in')]
    conns.append(f'    .{io}(io_in[{32 * i + 31}:{32 * i}]), .{stem}_out(io_out[{32 * i + 31}:{32 * i}]),')
  for i, m in enumerate(mems):
    hi, lo = 32 * i + 31, 32 * i
    conns += [f'    .{m}_mem_unit_addr_to_ram(mem_addr[{hi}:{lo}]), .{m}_mem_unit_data_in_to_ram(mem_wdata[{hi}:{lo}]),',
              f'    .{m}_mem_unit_data_out_from_ram(mem_rdata[{hi}:{lo}]), .{m}_mem_unit_w_rq_to_ram(mem_wreq[{i}]),']
  conns[-1] = conns[-1].rstrip(',')
  path.write_text('\n'.join([
      f'// Generated by rtl/gen_rtl.py for {arch}. Do not edit.',
      "// CGRA-ME's array (cgra_U0, cgrame.v) with its memory ports and IO pins as flat vectors:",
      '// port or pin i is bits [i*32 +: 32] (the SystemVerilog subset Yosys 0.33 reads).',
      '`default_nettype none',
      'module gru_array #(',
      '  parameter int MEM_PORTS = gru_cgra_cfg_pkg::MEM_PORTS,',
      '  parameter int IO_PINS = gru_cgra_cfg_pkg::IO_PINS',
      ') (',
      '  input  wire                         clk,',
      '  input  wire                         cgra_reset,',
      '  input  wire                         cgra_enable,',
      '  input  wire                         cfg_clk,',
      '  input  wire                         cfg_reset,',
      '  input  wire                         cfg_in,',
      '  output wire                         cfg_out,',
      '  output wire [MEM_PORTS*32-1:0]      mem_addr,',
      '  output wire [MEM_PORTS*32-1:0]      mem_wdata,',
      '  output wire [MEM_PORTS-1:0]         mem_wreq,',
      '  input  wire [MEM_PORTS*32-1:0]      mem_rdata,',
      '  input  wire [IO_PINS*32-1:0]        io_in,',
      '  output wire [IO_PINS*32-1:0]        io_out',
      ');',
      '  cgra_U0 cgra (',
      *conns,
      '  );',
      'endmodule',
      '`default_nettype wire', '']))


def write_pkg(path, arch, contexts, cfg, kernels, ii, mems, pins, table):
  n_k, n_r, bits = len(kernels), len(table), len(cfg[0])
  kw = max(1, (n_k - 1).bit_length())
  rev = list(reversed(table))  # concatenations list element RUNS-1 first (highest bits)
  run_kernel = ', '.join(f"{kw}'d{t['kernel']}" for t in rev)
  run_drain = ', '.join(f"32'h{t['drain']:08x}" for t in rev)
  run_tail = ', '.join(f"16'd{t['tail']}" for t in rev)
  lines = [
      f'// Generated by rtl/gen_rtl.py for {arch}. Do not edit.',
      '// Configurations and run table of one GRU block step on this array (rtl/gru_block.sv).',
      '/* verilator lint_off UNUSEDPARAM */',
      'package gru_cgra_cfg_pkg;',
      f'  localparam ARCH = "{arch}";  // untyped: Yosys has no string type',
      f'  localparam int MEM_PORTS = {len(mems)};  // {", ".join(mems)}',
      f'  localparam int IO_PINS = {len(pins)};  // {", ".join(pins)}',
      f'  localparam int CONTEXTS = {contexts};  // array contexts: the largest II of the schedule',
      f'  localparam int CFG_BITS = {bits};  // scan-chain length',
      f'  localparam int KERNELS = {n_k};',
      f'  localparam int KERNEL_W = {kw};',
      f'  localparam int RUNS = {n_r};  // kernel runs per block step',
      '  // Flat vectors (Yosys has no multi-dimensional packed parameters): element e of a table with W-bit\n'
      '  // elements is bits [e*W +: W]. CFG[k*CFG_BITS + i]: the i-th bit shifted into ConfigIn for kernel k:',
      *[f'  //   {i}: {k} (II {ii[k]})' for i, k in enumerate(kernels)],
      '  localparam logic [KERNELS*CFG_BITS-1:0] CFG = {',
      ',\n'.join(f'    {sv_bits(cfg[i])}' for i in reversed(range(n_k))),
      '  };',
      '  // Per run: kernel, IO-pin input values, drain-marker byte address, cycles to run after it.',
      f'  localparam logic [RUNS*KERNEL_W-1:0] RUN_KERNEL = {{{run_kernel}}};',
      f'  localparam logic [RUNS*32-1:0] RUN_DRAIN = {{{run_drain}}};',
      f'  localparam logic [RUNS*16-1:0] RUN_TAIL = {{{run_tail}}};',
      '  localparam logic [RUNS*IO_PINS*32-1:0] RUN_IO = {  // run r, pin p: bits [(r*IO_PINS + p)*32 +: 32]',
      ',\n'.join('    {' + ', '.join(f"32'h{v & 0xFFFFFFFF:08x}" for v in reversed(t['io'])) + '}'
                 for t in reversed(table)),
      '  };',
      'endpackage',
      '/* verilator lint_on UNUSEDPARAM */', '']
  path.write_text('\n'.join(lines))


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*', help='default: every array with a schedule')
  ap.add_argument('--reuse-work', action='store_true', help='use existing mapping work directories')
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  ap.add_argument('--check', action='store_true',
                  help='regenerate into a temporary directory and compare with rtl/generated/; writes nothing')
  args = ap.parse_args()
  specs = cgramap.load_specs(REPO / 'cgra' / 'mappings.yaml')
  specs['_run_tb'] = False
  specs['_jobs_file'] = 'cgra/mappings.yaml'
  archs = args.arch or list(specs['schedules'])
  all_jobs = [j for a in archs for j in jobs_for(specs, a)[1].values()]
  ensure_mapped(all_jobs, specs, args.reuse_work, args.workers)
  if not args.check:
    for a in archs:
      generate(a, specs)
    return 0
  diffs = []
  with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    for a in archs:
      generate(a, specs, Path(tmp))
      new = {f.name: f.read_bytes() for f in (Path(tmp) / a).iterdir()}
      old = {f.name: f.read_bytes() for f in (OUT / a).iterdir()} if (OUT / a).is_dir() else {}
      diffs += [f'{a}/{n}' for n in sorted(set(new) | set(old)) if new.get(n) != old.get(n)]
  for d in diffs:
    print('DIFF rtl/generated/' + d)
  print(f'gen_rtl.py --check: {len(archs)} arrays, {len(diffs)} files differ from rtl/generated/')
  return 1 if diffs else 0


if __name__ == '__main__':
  sys.exit(main())
