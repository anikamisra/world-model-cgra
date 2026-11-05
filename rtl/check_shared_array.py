"""Check the re-packed bitstreams of rtl/generated/<arch>/ on the shared array (Step 4).

Runs inside the wmcgra-hw container:  scripts/hw.sh python3 rtl/check_shared_array.py [--workers N]

rtl/gen_rtl.py runs every kernel of an array's schedule on one array generated with CONTEXTS = the
largest II, with each kernel's bitstream re-packed to that array's scan chain. This check runs the
Step 3 functional testbench of every scheduled kernel (tb/cgra_kernel/run_tb.py: same test case,
bit-exact against the native kernel) on rtl/generated/<arch>/cgrame.v with the re-packed bitstream
from gru_cgra_cfg_pkg.sv, and compares the kernel cycles with results/step3/mapping.csv.
Writes results/step4/shared_array.{json,md}; exits 1 unless every kernel passes with the same cycles.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'cgra'))
import map as cgramap  # noqa: E402
import schedule  # noqa: E402

GEN = REPO / 'rtl' / 'generated'
OUT = REPO / 'results' / 'step4'
WORK = Path(os.environ.get('STEP4_WORK', '/artifacts/work/step4/shared_array'))


def cfg_bits(pkg_text, index):
  """Bit list (shift order) of kernel `index` from gru_cgra_cfg_pkg.sv (CFG[index*CFG_BITS + i])."""
  n = int(re.search(r'localparam int CFG_BITS = (\d+);', pkg_text).group(1))
  block = pkg_text[pkg_text.index('CFG = {'):]
  lits = re.findall(r"(\d+)'h([0-9a-f]+)", block[:block.index('};')])
  assert all(int(w) == n for w, _ in lits)
  value = int(lits[::-1][index][1], 16)  # the package lists kernel KERNELS-1 first
  return [(value >> i) & 1 for i in range(n)]


def configurator(bits):
  """A CGRA_configurator (CGRA-ME's format) shifting `bits` in order after one pad bit."""
  body = ',\n'.join(f"\t\t1'b{b}" for b in bits)
  return (f'module CGRA_configurator(input clock, input enable, input sync_reset, output reg bitstream, output reg done);\n'
          f'    localparam TOTAL_NUM_BITS = {len(bits) + 1};\n'
          f'\treg [0:TOTAL_NUM_BITS-1] storage = {{\n{body}\n\t}};\n'
          '\treg [31:0] next_pos;\n\talways @(posedge clock) begin\n'
          "\t\tif (sync_reset) begin next_pos <= 0; bitstream <= 1'b0; done <= 0; end\n"
          "\t\telse if (next_pos >= TOTAL_NUM_BITS) begin done <= 1; bitstream <= 1'b0; end\n"
          '\t\telse if (enable) begin bitstream <= storage[next_pos]; next_pos <= next_pos + 1; end\n'
          '\tend\nendmodule\n')


def check(task):
  arch, kernel, index, ii, job = task
  manifest_dir = GEN / arch
  work = WORK / f'{arch}__{kernel}'
  if work.exists():
    shutil.rmtree(work)
  (work / 'rtl').mkdir(parents=True)
  shutil.copy(manifest_dir / 'cgrame.v', work / 'rtl' / 'cgrame.v')
  shutil.copy(cgramap.WORK / job / 'mapping.dot', work / 'mapping.dot')
  (work / 'testbench.v').write_text(configurator(cfg_bits((manifest_dir / 'gru_cgra_cfg_pkg.sv').read_text(), index)))
  r = subprocess.run([sys.executable, str(REPO / 'tb' / 'cgra_kernel' / 'run_tb.py'), str(work), schedule.base(kernel),
                      str(ii)], capture_output=True, text=True)
  lines = [l for l in r.stdout.splitlines() if l.startswith('{')]
  res = json.loads(lines[-1]) if lines else {'pass': False, 'error': (r.stderr or r.stdout)[-300:]}
  return dict(arch=arch, kernel=kernel, ii=ii, **res)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  args = ap.parse_args()
  step3 = {(r['kernel'], r['arch_opts']): r for r in csv.DictReader(open(REPO / 'results' / 'step3' / 'mapping.csv'))}
  tasks, meta = [], {}
  for d in sorted(GEN.iterdir()):
    if not (d / 'manifest.json').is_file():
      continue
    m = json.loads((d / 'manifest.json').read_text())
    meta[m['arch']] = m
    for i, k in enumerate(m['kernels']):
      tasks.append((m['arch'], k['kernel'], i, k['ii'], k['job']))
  with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
    rows = list(ex.map(check, tasks))
  for r in rows:
    ref = step3[(r['kernel'], meta[r['arch']]['arch_opts'])]
    r['step3_kernel_cycles'] = int(ref['kernel_cycles'])
    r['same_cycles'] = r.get('kernel_cycles') == r['step3_kernel_cycles']
  ok = all(r.get('pass') and r['same_cycles'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'shared_array.json').write_text(json.dumps(dict(pass_=ok, rows=rows), indent=1).replace('"pass_"', '"pass"') + '\n')
  md = ['# Kernels on the shared array (Step 4)', '',
        'Machine-written by `rtl/check_shared_array.py`: every scheduled kernel\'s Step 3 functional testbench '
        '(`tb/cgra_kernel/run_tb.py`, bit-exact against the native kernel) on the array of `rtl/generated/<arch>/` '
        '(CGRA-ME Verilog with CONTEXTS = the schedule\'s largest II) with the bitstream re-packed by `rtl/gen_rtl.py`.', '',
        '| Array | Contexts | Chain bits | Kernel | II | Testbench | Kernel cycles | Step 3 kernel cycles |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    m = meta[r['arch']]
    md.append(f"| {r['arch']} | {m['contexts']} | {m['cfg_bits']} | {r['kernel']} | {r['ii']} | "
              f"{'PASS' if r.get('pass') else 'FAIL'} | {r.get('kernel_cycles')} | {r['step3_kernel_cycles']} |")
  md += ['', f"**{'PASS' if ok else 'FAIL'}**", '']
  (OUT / 'shared_array.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
