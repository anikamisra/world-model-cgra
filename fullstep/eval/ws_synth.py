"""Synthesize the weight-stationary GRU block with main's flow (eval/synth.py): Yosys 0.33, ABC, Nangate45.

  WMCGRA_LIBERTY=.../NangateOpenCellLibrary_typical.lib python -m fullstep.eval.ws_synth

Same script as main's: read; hierarchy; keep the hierarchy of ws_pe, ws_pwl and ws_gate and flatten the
rest (the tanh ROM into ws_pwl; controller, host decode and drain counters into the top); synth; dfflibmap
-liberty; abc -liberty with main's ABC script ending in `stime -p`; opt_clean; stat -liberty.
  area    Nangate45 standard-cell area (no wiring, placement or clock tree), per module type and in total.
  timing  ABC's delay of each mapped module's longest combinational path (registers and module ports are path
          ends), main's measure of the clock bound.
  memories  the weight banks, x buffer and h buffer (fullstep/rtl/ws_ram.sv) are black boxes, reported as SRAM
          bits and ports, as main reports its scratchpad.
Writes fullstep/results/ws_synth.{json,md} and a comparison with gru 4x4 (results/step5/synth.json, cycles.csv).
"""
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
OUT = REPO / 'fullstep' / 'results'
WORK = Path(os.environ.get('WS_WORK', '/tmp/ws_work')) / 'synth'
LIB = Path(os.environ.get('WMCGRA_LIBERTY', '/artifacts/pdk/nangate45/NangateOpenCellLibrary_typical.lib'))
LIB_SHA256 = '8d540a4d4cf6d09d27c87ad067857a9c0c2eeb023ab7a56e058cd3113db4e9b1'  # scripts/setup_pdk.sh
ABC_SCRIPT = '+strash;&get,-n;&fraig,-x;&put;scorr;dc2;dretime;strash;&get,-n;&dch,-f;&nf;&put;topo;stime,-p'  # eval/synth.py
TOP = 'ws_gru_block'
KEEP = ('ws_pe', 'ws_pwl', 'ws_gate')
SOURCES = ['rtl/gru_params_pkg.sv', 'fullstep/rtl/ws_tanh_rom.sv', 'fullstep/rtl/ws_pe.sv', 'fullstep/rtl/ws_pwl.sv',
           'fullstep/rtl/ws_gate.sv', 'fullstep/rtl/ws_gru_block.sv']
MEMORIES = dict(banks=dict(count=16, words=780, bits=16, ports='1 RW'), x=dict(count=1, words=64, bits=16, ports='1 RW'),
                h=dict(count=1, words=64, bits=16, ports='1 R + 1 W'))
HOST_CYCLES = 128   # x in, h out, 1 word per cycle (main's convention, results/step5/cycles.csv)


def parse(text):
  """Per-module area and ABC delay (main's eval/synth.py parse, extended to every module)."""
  areas = {m: float(a) for m, a in re.findall(r"Chip area for module '\\([^']+)': ([0-9.]+)", text)}
  total = float(re.findall(r"Chip area for top module '\\([^']+)': ([0-9.]+)", text)[-1][1])
  delays, module = {}, None
  for line in text.splitlines():
    m = re.search(r"Extracting gate netlist of module `\\([^']+)'", line)
    if m:
      module = m.group(1)
    m = re.search(r'ABC: WireLoad.*Delay =\s*([0-9.]+) ps', line)
    if m and module:
      delays[module] = max(delays.get(module, 0.0), float(m.group(1)))
  return areas, delays, total


def main():
  if hashlib.sha256(LIB.read_bytes()).hexdigest() != LIB_SHA256:
    sys.exit(f'{LIB}: not main\'s Nangate45 liberty (SHA256 mismatch; scripts/setup_pdk.sh)')
  WORK.mkdir(parents=True, exist_ok=True)
  log = WORK / 'ws.log'
  script = '; '.join([
      f'read_verilog -sv {" ".join(SOURCES)}', 'read_verilog -sv -lib fullstep/rtl/ws_ram.sv',
      f'hierarchy -check -top {TOP}', f'setattr -mod -set keep_hierarchy 1 {" ".join(KEEP)}', 'flatten',
      f'synth -top {TOP}', f'dfflibmap -liberty {LIB}', f'abc -liberty {LIB} -script {ABC_SCRIPT}', 'opt_clean',
      f'stat -liberty {LIB} -top {TOP}'])
  r = subprocess.run(['yosys', '-l', str(log), '-q', '-p', script], cwd=REPO, capture_output=True, text=True)
  if r.returncode != 0:
    sys.exit(f'yosys failed: {(r.stderr or r.stdout)[-1500:]}')
  text = log.read_text()
  areas, delays, total = parse(text)
  mods = {}
  for m in (TOP, *KEEP):
    key = m if m in areas else None
    mods[m] = dict(area_um2=round(areas[key], 1) if key else None,
                   delay_ps=round(delays[key], 1) if key in delays else None)
  inst = dict(ws_pe=16, ws_gate=1, ws_pwl=3)
  assert abs(total - mods[TOP]['area_um2'] - sum(n * mods[m]['area_um2'] for m, n in inst.items())) < 1, 'area sum'
  slow = max(((m, v['delay_ps']) for m, v in mods.items() if v['delay_ps']), key=lambda kv: kv[1])
  sram_bits = sum(v['count'] * v['words'] * v['bits'] for v in MEMORIES.values())
  version = subprocess.run(['yosys', '-V'], capture_output=True, text=True).stdout.strip()

  # comparison with gru 4x4 (main's measured RTL and synthesis)
  cyc = {r['arch']: r for r in csv.DictReader(open(REPO / 'results' / 'step5' / 'cycles.csv'))}['gru4']
  g4 = json.load(open(REPO / 'results' / 'step5' / 'synth.json'))['arrays']['gru4']
  ver = json.loads((OUT / 'ws_verify.json').read_text())
  ws_cycles = sorted({c for row in ver['rows'] if row.get('test') == 'test_gru_block' for c in row.get('cycles', [])})
  assert len(ws_cycles) == 1, ws_cycles
  wc = ws_cycles[0]
  g4_path = g4['array']['max_delay_ps']
  cmp = dict(
      gru4=dict(start_to_done=int(cyc['rtl_start_to_done']), with_host=int(cyc['rtl_with_host']), path_ps=g4_path,
                area_um2=g4['total_area_um2'], sram_bits=g4['scratchpad']['words'] * g4['scratchpad']['bits_per_word'],
                rom_bits=g4['config_rom']['bits']),
      ws=dict(start_to_done=wc, with_host=wc + HOST_CYCLES, path_ps=slow[1], area_um2=round(total, 1),
              sram_bits=sram_bits, rom_bits=0))
  for v in cmp.values():
    v['time_us'] = round(v['with_host'] * v['path_ps'] * 1e-6, 3)
    v['clock_mhz'] = round(1e6 / v['path_ps'], 1)
    v['gru_step_8_arrays_us'] = v['time_us']
    v['gru_step_1_array_us'] = round(8 * v['time_us'], 3)
  cmp['speedup_time'] = round(cmp['gru4']['time_us'] / cmp['ws']['time_us'], 1)
  cmp['speedup_cycles'] = round(cmp['gru4']['with_host'] / cmp['ws']['with_host'], 1)
  cmp['area_ratio'] = round(cmp['gru4']['area_um2'] / cmp['ws']['area_um2'], 2)
  cmp['perf_per_area_ratio'] = round(cmp['speedup_time'] * cmp['area_ratio'], 1)

  res = dict(yosys=version, liberty=LIB.name, liberty_sha256=LIB_SHA256, total_area_um2=round(total, 1),
             modules=mods, instances=inst,
             max_delay_ps=slow[1], max_delay_module=slow[0], memories=MEMORIES, sram_bits=sram_bits,
             comparison=cmp)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'ws_synth.json').write_text(json.dumps(res, indent=1) + '\n')
  md = to_md(res)
  (OUT / 'ws_synth.md').write_text(md)
  print(md)


def to_md(r):
  c = r['comparison']
  g, w = c['gru4'], c['ws']
  L = ['# Weight-stationary GRU block: synthesis and comparison with gru 4x4', '',
       '<!-- Written by fullstep/eval/ws_synth.py. Do not edit. -->', '',
       f"{r['yosys']}, ABC, {r['liberty']} (main's flow and library). Standard cells only; memories are black boxes.", '',
       '| module | what | instances | area per instance (µm²) | area (µm²) | ABC delay (ps) |', '|---|---|---|---|---|---|']
  what = dict(ws_pe='MAC PE: w register, 16x16 multiplier as two 16x8 halves, product register, 3-entry accumulator ring, 96-bit drain',
              ws_gate='gating unit, without its 3 tanh PWL units', ws_pwl='tanh PWL unit (ROM, 15x7 multiplier)',
              ws_gru_block='top only: controller, host decode and read mux, drain counter, x broadcast register')
  for m in ('ws_pe', 'ws_gate', 'ws_pwl', 'ws_gru_block'):
    v = r['modules'][m]
    n = r['instances'].get(m, 1)
    L.append(f"| {m} | {what[m]} | {n} | {v['area_um2']:,.0f} | {n * v['area_um2']:,.0f} | "
             f"{v['delay_ps'] if v['delay_ps'] is not None else '-'} |")
  L += ['', f"Total logic area: **{r['total_area_um2']:,.0f} µm²**. Clock bound: **{r['max_delay_ps']:.0f} ps** "
        f"({r['max_delay_module']}).", '',
        '| memory | count | words × bits | ports |', '|---|---|---|---|']
  for k, v in r['memories'].items():
    L.append(f"| {k} | {v['count']} | {v['words']} × {v['bits']} | {v['ports']} |")
  L += ['', f"SRAM: {r['sram_bits']:,} bits.", '',
        '## One GRU block step vs gru 4x4 (both measured RTL + same synthesis flow)', '',
        '| | start to done (cycles) | with host I/O (cycles) | clock bound (ps) | time (µs) | logic area (µm²) | SRAM bits | config ROM bits |',
        '|---|---|---|---|---|---|---|---|',
        f"| gru 4x4 (main) | {g['start_to_done']:,} | {g['with_host']:,} | {g['path_ps']:.0f} | {g['time_us']:.2f} | "
        f"{g['area_um2']:,.0f} | {g['sram_bits']:,} | {g['rom_bits']:,} |",
        f"| weight-stationary 4x4 | {w['start_to_done']:,} | {w['with_host']:,} | {w['path_ps']:.0f} | {w['time_us']:.2f} | "
        f"{w['area_um2']:,.0f} | {w['sram_bits']:,} | 0 |", '',
        f"Speedup: **{c['speedup_time']}×** in time ({c['speedup_cycles']}× in cycles); "
        f"gru 4x4 has {c['area_ratio']}× the logic area, so performance per logic area is {c['perf_per_area_ratio']}×. "
        f"A full GRU step (8 blocks): {w['gru_step_8_arrays_us']:.2f} µs with 8 arrays, {w['gru_step_1_array_us']:.2f} µs on "
        f"one array holding all 8 blocks' weights (gru 4x4: {g['gru_step_8_arrays_us']:.2f} / {g['gru_step_1_array_us']:.2f} µs). "
        'Host I/O is main\'s convention (2B words at 1 word per cycle, not overlapped).', '']
  return '\n'.join(L)


if __name__ == '__main__':
  main()
