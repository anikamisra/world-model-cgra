"""Step 0 CGRA-ME toolchain proof. Runs inside the wmcgra-hw container:
    scripts/hw.sh python3 tb/cgrame_smoke/run_smoke.py

For CGRA-ME's bundled microbench/mac kernel on the built-in ADRES 4x4 architecture:
  1. C -> DFG with CGRA-ME's own flow (benchmarks/rules.mk, clang/opt 14, DFG pass plugin);
  2. map with each available mapper at II = 1 and 2 (ILPMapper only if a Gurobi license is mounted);
  3. generate the array Verilog (--gen-verilog) and the bitstream configurator (--gen-testbench);
  4. simulate with cocotb (test_cgrame_smoke.py).

Simulations per mapping:
  * required: Verilator with CGRA-ME's don't-care configuration bits (emitted as 1'bx) pinned to 0,
    and again pinned to 1. A physical bitstream must hold concrete values; passing with both
    shows the result does not depend on them.
  * informational: Icarus (4-state) on the raw bitstream, X bits kept, with a time limit.
Writes results/step0/cgrame_smoke.json and .md. Exit code 0 only if every required run passes.
"""
import json
import os
import re
import shutil
import signal
import subprocess
from concurrent.futures import ProcessPoolExecutor
import sys
import time
from pathlib import Path

REPO = Path('/work')
TB = REPO / 'tb' / 'cgrame_smoke'
WORK = Path('/artifacts/work/step0/cgrame_smoke')
RESULTS = REPO / 'results' / 'step0'
ARCH = ['-c', 'adres', '--arch-opts', 'rows=4 cols=4']
IIS = [1, 2]
ITERS = 32
SIMS = [  # (name, simulator, don't-care fill, required)
    ('verilator_dc0', 'verilator', '0', True),
    ('verilator_dc1', 'verilator', '1', True),
    ('icarus_raw', 'icarus', None, False),
]
ICARUS_LIMIT_S = 180


def run(cmd, cwd, log):
  with open(log, 'w') as f:
    return subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT).returncode


def ram_words():
  return [((k * 37 + 11) % 201) - 100 for k in range(1024)]  # deterministic signed words


def output_pin(mapping_dot):
  m = re.search(r'"\d+:io_top_(\d+)\.IOPin\.io"[^\]]*maps_to_op=i8_output', mapping_dot.read_text())
  return int(m.group(1))


def sim_one(out, name, simulator, fill, ii, out_pin, ram_hex):
  """Build and run one cocotb simulation; returns the result dict."""
  from cocotb.runner import get_results, get_runner
  build_dir = out / f'sim_{name}'
  build_dir.mkdir(parents=True, exist_ok=True)
  text = (out / 'testbench.v').read_text()
  if fill is not None:
    text = text.replace("1'bx", f"1'b{fill}")
  (build_dir / 'configurator.v').write_text(text)
  shutil.copy(ram_hex, build_dir / 'ram_init.hex')  # smoke_top.sv: $readmemh("ram_init.hex")
  res_json = build_dir / 'result.json'
  runner = get_runner(simulator)
  args = ['-Wno-fatal', '-Wno-lint', '-Wno-style'] if simulator == 'verilator' else []
  runner.build(sources=[out / 'rtl' / 'cgrame.v', build_dir / 'configurator.v', TB / 'smoke_top.sv'],
               hdl_toplevel='smoke_top', build_dir=build_dir, build_args=args, always=True,
               timescale=('1ns', '1ps'))
  xml = runner.test(hdl_toplevel='smoke_top', test_module='test_cgrame_smoke', build_dir=build_dir,
                    test_dir=build_dir,
                    extra_env={'SMOKE_OUT_PIN': str(out_pin), 'SMOKE_II': str(ii),
                               'SMOKE_ITERS': str(ITERS), 'SMOKE_RAM_HEX': str(ram_hex),
                               'SMOKE_RESULT_JSON': str(res_json), 'PYTHONPATH': str(TB)})
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {}
  detail.pop('samples_head', None)
  return {**detail, 'pass': ntests == 1 and nfail == 0}


def one_run(job):
  """Map, generate and simulate one (mapper, II); returns its row of the summary."""
  mapper, ii, bench, ram_hex = job
  bench, ram_hex = Path(bench), Path(ram_hex)
  out = WORK / f'{mapper}_ii{ii}'
  out.mkdir()
  # ILPMapper: topological-order mode adds CGRA-ME's TopologicalOrdering/EdgeUsage constraints, which
  # forbid routes that loop back on themselves detached from their source (the default omits them).
  opts = (['--mapper-opts', 'ILPMapper.max_threads=1 ILPMapper.enable_topological_order_mode=1']
          if mapper == 'ILPMapper' else [])
  t0 = time.time()
  rc = run(['cgrame', *ARCH, '-i', str(ii), '-m', mapper, *opts, '-t', '600',
            '-g', str(bench / 'graph_loop.dot'), '-o', 'mapping.dot'], out, out / 'map.log')
  row = {'mapper': mapper, 'ii': ii, 'map_time_s': round(time.time() - t0, 2),
         'mapped': rc == 0 and 'Mapping Success: 1' in (out / 'map.log').read_text()}
  if not row['mapped']:
    return row
  (out / 'rtl').mkdir()
  row['verilog'] = run(['cgrame', *ARCH, '-i', str(ii), '--gen-verilog', 'rtl'],
                       out, out / 'genv.log') == 0 and (out / 'rtl' / 'cgrame.v').is_file()
  row['testbench'] = run(['cgrame', *ARCH, '-i', str(ii), '-g', str(bench / 'graph_loop.dot'),
                          '-l', 'mapping.dot', '--gen-testbench'], out, out / 'gentb.log') == 0 \
      and (out / 'testbench.v').is_file()
  if not (row['verilog'] and row['testbench']):
    return row
  tb_text = (out / 'testbench.v').read_text()
  row['bitstream_bits'] = int(re.search(r'TOTAL_NUM_BITS = (\d+)', tb_text).group(1))
  row['dont_care_bits'] = tb_text.count("1'bx")
  row['out_pin'] = output_pin(out / 'mapping.dot')
  for name, simulator, fill, required in SIMS:
    args = [str(out), name, simulator, fill, ii, row['out_pin'], str(ram_hex)]
    if required:
      try:
        row[name] = sim_one(Path(args[0]), *args[1:6], Path(args[6]))
      except Exception as e:  # build or run failure
        row[name] = {'pass': False, 'error': str(e)[:300]}
    else:  # separate process so a hung event-driven simulation can be stopped
      # Own session, so a timeout kills the whole group: vvp is a grandchild that would outlive
      # its parent and keep the work directory busy.
      proc = subprocess.Popen([sys.executable, __file__, '--sim-one', json.dumps(args)],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
      try:
        stdout, _ = proc.communicate(timeout=ICARUS_LIMIT_S)
        row[name] = json.loads(stdout.strip().splitlines()[-1])
      except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.communicate()
        row[name] = {'pass': False, 'error': f'timed out after {ICARUS_LIMIT_S} s'}
      except Exception as e:
        row[name] = {'pass': False, 'error': str(e)[:300]}
  return row


def main():
  if WORK.exists():
    try:
      shutil.rmtree(WORK)
    except OSError:  # NFS keeps files a killed simulation still held open (.nfs*): set the old tree aside
      WORK.rename(WORK.with_name(f'{WORK.name}.old-{os.getpid()}'))
  bench = WORK / 'mac'
  shutil.copytree(Path(os.environ['CGRAME_BUILD']) / 'benchmarks' / 'microbench' / 'mac', bench)
  mk = bench / 'Makefile'
  mk.write_text(mk.read_text().replace('include ../../rules.mk',
                                       f"include {os.environ['CGRAME_BUILD']}/benchmarks/rules.mk"))
  RESULTS.mkdir(parents=True, exist_ok=True)
  ram_hex = WORK / 'ram_init.hex'
  ram_hex.write_text(''.join(f'{v & 0xFFFFFFFF:08x}\n' for v in ram_words()))

  dfg_ok = run(['make'], bench, WORK / 'dfg.log') == 0 and (bench / 'graph_loop.dot').is_file()
  license_ok = Path(os.environ.get('GRB_LICENSE_FILE', '/opt/gurobi/gurobi.lic')).is_file()
  mappers = ['ClusteredMapper'] + (['ILPMapper'] if license_ok else [])
  skipped = [] if license_ok else ['ILPMapper (no Gurobi license mounted)']

  # The four runs are independent (own directories), so they run in parallel.
  jobs = [(mapper, ii, str(bench), str(ram_hex)) for mapper in mappers for ii in IIS]
  with ProcessPoolExecutor(max_workers=len(jobs)) as ex:
    rows = list(ex.map(one_run, jobs))

  required = [n for n, _, _, r in SIMS if r]
  ok = dfg_ok and bool(rows) and all(
      r['mapped'] and r.get('verilog') and r.get('testbench') and all(r[n]['pass'] for n in required)
      for r in rows)
  summary = {'benchmark': 'microbench/mac', 'arch': 'adres rows=4 cols=4', 'dfg_generated': dfg_ok,
             'iterations_checked': ITERS - 1, 'required_sims': required, 'runs': rows,
             'skipped': skipped, 'pass': ok}
  (RESULTS / 'cgrame_smoke.json').write_text(json.dumps(summary, indent=2) + '\n')

  def cell(d):
    if not d:
      return '-'
    return 'PASS' if d.get('pass') else ('FAIL' + (f" ({d['error']})" if 'error' in d else ''))

  lines = ['# CGRA-ME smoke run (Step 0)', '',
           'Machine-written by `tb/cgrame_smoke/run_smoke.py`. Kernel: CGRA-ME `microbench/mac` '
           '(`sum += a[i]*b[i]`) on the built-in `adres` 4x4 architecture; DFG from CGRA-ME\'s own '
           'C flow (clang/opt 14).', '',
           f'DFG generated: {dfg_ok}. Skipped: {", ".join(skipped) or "none"}.', '',
           '| Mapper | II | Mapped | Map time (s) | Bitstream bits | Don\'t-care bits | Out pin | '
           'Verilator (dc=0) | Verilator (dc=1) | Icarus (raw X, info) | Latency (cycles) | Fill transient |',
           '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    v = r.get('verilator_dc0', {})
    lines.append(f"| {r['mapper']} | {r['ii']} | {r['mapped']} | {r['map_time_s']} | "
                 f"{r.get('bitstream_bits')} | {r.get('dont_care_bits')} | io_top_{r.get('out_pin')} | "
                 f"{cell(r.get('verilator_dc0'))} | {cell(r.get('verilator_dc1'))} | "
                 f"{cell(r.get('icarus_raw'))} | {v.get('latency_cycles')} | {v.get('fill_transient')} |")
  lines += ['', f'Pass criterion (required runs): after a fixed latency, the output pin advances by '
            f'exactly a[k]*b[k] (32-bit) every II cycles for {ITERS - 1} consecutive iterations.',
            '', f'**Overall: {"PASS" if ok else "FAIL"}**', '']
  (RESULTS / 'cgrame_smoke.md').write_text('\n'.join(lines))
  print('\n'.join(lines))
  return 0 if ok else 1


if __name__ == '__main__':
  if len(sys.argv) == 3 and sys.argv[1] == '--sim-one':
    out, name, simulator, fill, ii, pin, ram = json.loads(sys.argv[2])
    try:
      result = sim_one(Path(out), name, simulator, fill, ii, pin, Path(ram))
    except Exception as e:
      result = {'pass': False, 'error': str(e)[:300]}
    print(json.dumps(result))
    sys.exit(0)
  sys.exit(main())
