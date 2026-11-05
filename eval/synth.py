"""Synthesize each array with Yosys and the Nangate45 cell library (spec §6 Step 5).

Runs inside the wmcgra-hw container:  python3 eval/synth.py [--arch A ...] [--workers N]
Needs the library from scripts/setup_pdk.sh (/artifacts/pdk/nangate45/, SHA256-checked).

Per array of rtl/generated/:
  array       CGRA-ME's array, cgra_U0 (rtl/generated/<arch>/cgrame.v, generated with CONTEXTS contexts).
              Every module type cgra_U0 instantiates (PEs, memory ports, IO cells, context counters)
              keeps its hierarchy and is flattened inside, so ABC maps and times each one whole; the
              array's area sums its instances.
  controller  rtl/gru_block.sv with the array, the scratchpad and the configuration memory as black
              boxes: the run controller and the scan-chain loader, flattened.
  memories    not synthesized as logic (Step 4 review): the scratchpad is reported as SRAM capacity and
              port count, the configuration memory (rtl/gru_cfg_rom.sv: every scheduled kernel's
              bitstream) as ROM bits.
Flow (Yosys 0.33, ABC): read; hierarchy; [setattr keep_hierarchy; flatten]; synth; dfflibmap
-liberty; abc -liberty with ABC's standard mapping script followed by `stime -p`; opt_clean;
stat -liberty.
  area    Nangate45 cell area in um^2 (standard cells only: no wiring, placement or clock tree).
  timing  ABC's delay of each mapped module's longest combinational path (registers and module ports
          are path ends): a lower bound on the clock period, because HyCUBE-style routing can chain
          several PEs' crossbars in one cycle and those paths cross module boundaries.
Writes results/step5/synth.{json,md}; Yosys logs go to $STEP5_WORK/synth/<arch>/.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
GEN = REPO / 'rtl' / 'generated'
OUT = REPO / 'results' / 'step5'
WORK = Path(os.environ.get('STEP5_WORK', '/artifacts/work/step5')) / 'synth'
LIB = Path(os.environ.get('WMCGRA_LIBERTY', '/artifacts/pdk/nangate45/NangateOpenCellLibrary_typical.lib'))
LIB_SHA256 = '8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1'  # scripts/setup_pdk.sh
ABC_SCRIPT = '+strash;&get,-n;&fraig,-x;&put;scorr;dc2;dretime;strash;&get,-n;&dch,-f;&nf;&put;topo;stime,-p'
sys.path.insert(0, str(REPO))
from golden import params as P  # noqa: E402


def submodule_types(cgrame_v):
  body = re.search(r'^module cgra_U0 .*?^endmodule', cgrame_v.read_text(), re.S | re.M).group(0)
  return Counter(re.findall(r'^\s+([A-Za-z_]\w*)\s+(?:#\(.*?\)\s*)?[A-Za-z_]\w*\s*\(\s*$', body, re.M))


def yosys(script, log):
  log.parent.mkdir(parents=True, exist_ok=True)
  r = subprocess.run(['yosys', '-l', str(log), '-q', '-p', script], cwd=REPO, capture_output=True, text=True)
  if r.returncode != 0:
    raise RuntimeError(f'yosys failed ({log}): {(r.stderr or r.stdout)[-800:]}')
  return log.read_text()


def parse(log_text, top):
  area = float(re.findall(rf"Chip area for (?:top )?module '\\{re.escape(top)}': ([0-9.]+)", log_text)[-1])
  delays = {}
  module = None
  for line in log_text.splitlines():
    m = re.search(r"Extracting gate netlist of module `\\([^']+)'", line)
    if m:
      module = m.group(1)
    m = re.search(r'ABC: WireLoad.*Delay =\s*([0-9.]+) ps', line)
    if m and module:
      delays[module] = max(delays.get(module, 0.0), float(m.group(1)))
  return area, delays


def synth_array(arch):
  cgrame = GEN / arch / 'cgrame.v'
  types = submodule_types(cgrame)
  lib = str(LIB)
  script = '; '.join([
      f'read_verilog {cgrame.relative_to(REPO)}', 'hierarchy -check -top cgra_U0',
      f'setattr -mod -set keep_hierarchy 1 {" ".join(sorted(types))}', 'flatten', 'synth -top cgra_U0',
      f'dfflibmap -liberty {lib}', f'abc -liberty {lib} -script {ABC_SCRIPT}', 'opt_clean',
      f'stat -liberty {lib} -top cgra_U0'])
  text = yosys(script, WORK / arch / 'array.log')
  area, delays = parse(text, 'cgra_U0')
  per_type = {}
  for t, n in sorted(types.items()):
    a = re.findall(rf"Chip area for module '\\{re.escape(t)}': ([0-9.]+)", text)
    per_type[t] = dict(instances=n, area_um2=round(float(a[-1]), 3) if a else None,
                       delay_ps=round(delays[t], 2) if t in delays else None)
  slowest = max((d for d in delays.items()), key=lambda kv: kv[1])
  return dict(area_um2=round(area, 3), module_types=per_type, max_delay_ps=round(slowest[1], 2),
              max_delay_module=slowest[0])


def synth_controller(arch):
  lib = str(LIB)
  script = '; '.join([
      f'read_verilog -sv rtl/gru_params_pkg.sv rtl/generated/{arch}/gru_cgra_cfg_pkg.sv rtl/gru_block.sv',
      f'read_verilog -sv -lib rtl/generated/{arch}/gru_array.sv rtl/gru_scratchpad.sv rtl/gru_cfg_rom.sv',
      'hierarchy -check -top gru_block', 'synth -top gru_block -flatten', f'dfflibmap -liberty {lib}',
      f'abc -liberty {lib} -script {ABC_SCRIPT}', 'opt_clean', f'stat -liberty {lib} -top gru_block'])
  text = yosys(script, WORK / arch / 'controller.log')
  area, delays = parse(text, 'gru_block')
  return dict(area_um2=round(area, 3), max_delay_ps=round(max(delays.values()), 2) if delays else None)


def task(job):
  arch, part = job
  return arch, part, (synth_array if part == 'array' else synth_controller)(arch)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*')
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  args = ap.parse_args()
  import hashlib
  assert hashlib.sha256(LIB.read_bytes()).hexdigest() == LIB_SHA256, f'{LIB}: not the pinned library (setup_pdk.sh)'
  archs = args.arch or sorted(d.name for d in GEN.iterdir() if (d / 'manifest.json').is_file())
  version = subprocess.run(['yosys', '-V'], capture_output=True, text=True).stdout.strip()
  with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
    done = list(ex.map(task, [(a, p) for a in archs for p in ('array', 'controller')]))
  res = {a: {} for a in archs}
  for a, part, r in done:
    res[a][part] = r
  words = (P.CGRA_MEM_BYTES - P.CGRA_MEM_LO) // 2
  for a in archs:
    m = json.loads((GEN / a / 'manifest.json').read_text())
    res[a]['scratchpad'] = dict(words=words, bits_per_word=16, bytes=2 * words, ports=len(m['memory_ports']) + 1,
                                note='SRAM, not synthesized: one port per array memory port plus the host port')
    res[a]['config_rom'] = dict(bits=len(m['kernels']) * m['cfg_bits'], kernels=len(m['kernels']), chain_bits=m['cfg_bits'],
                                note='ROM, not synthesized: every scheduled kernel\'s bitstream, read 1 bit per cycle')
    res[a]['total_area_um2'] = round(res[a]['array']['area_um2'] + res[a]['controller']['area_um2'], 3)
    res[a]['contexts'] = m['contexts']
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'synth.json').write_text(json.dumps(dict(yosys=version, liberty=LIB.name, liberty_sha256=LIB_SHA256,
                                                  arrays=res), indent=1) + '\n')
  md = ['# Synthesis (Step 5)', '',
        f'Machine-written by `eval/synth.py`: {version}, Nangate45 Open Cell Library `{LIB.name}` (typical corner, '
        'SHA256 in `results/step5/synth.json`). Area: standard-cell area in um^2 (no wiring, placement or clock tree). '
        'Timing: ABC\'s longest combinational path inside one mapped module (registers and module ports are path '
        'ends), a lower bound on the clock period, since routes through several PEs in one cycle cross modules. '
        'Power: not measured.', '',
        '| Array | Contexts | Array area (um^2) | Controller (um^2) | Total logic (um^2) | Slowest module path (ps) | Scratchpad (SRAM, not synthesized) | Configuration memory (ROM, not synthesized) |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
  for a in archs:
    r = res[a]
    md.append(f"| {a} | {r['contexts']} | {r['array']['area_um2']:.0f} | {r['controller']['area_um2']:.0f} | "
              f"{r['total_area_um2']:.0f} | {r['array']['max_delay_ps']:.0f} ({r['array']['max_delay_module']}) | "
              f"{r['scratchpad']['bytes']} B, {r['scratchpad']['ports']} ports | "
              f"{r['config_rom']['kernels']} x {r['config_rom']['chain_bits']} = {r['config_rom']['bits']} bits |")
  md += ['', '| Array | Module type | Instances | Area per instance (um^2) | Longest path (ps) |', '| --- | --- | --- | --- | --- |']
  for a in archs:
    for t, v in res[a]['array']['module_types'].items():
      md.append(f"| {a} | `{t}` | {v['instances']} | {v['area_um2'] if v['area_um2'] is not None else '-'} | "
                f"{v['delay_ps'] if v['delay_ps'] is not None else '-'} |")
  md += ['', '`-`: CGRA-ME\'s context counter is a parameterized module, which Yosys specializes per parameter set; '
         '`keep_hierarchy` names the unspecialized module only, so the counters are flattened into `cgra_U0`. Their '
         'area is in the array total but not listed per type.', '']
  (OUT / 'synth.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
