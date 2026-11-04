"""cocotb regression of rtl/gru_block.sv on every array (spec §6 Step 5).

Runs inside the wmcgra-hw container:
  python3 tb/gru_block/run_regression.py [--arch A ...] [--blocks 0 ...] [--workers N]

Every committed vector file (vectors/size1m/{directed,imagine,observe}/*.npz) and every requested
block (default block 0) runs on every array of rtl/generated/:
  1. golden/npz2hex.py writes the block's hex files: W, b, h0, x and h_expect, the fixed-point golden
     model run as a closed loop (spec §3.2); imagine/observe files use params/size1m_core_params.npz;
  2. gru_block_tb.sv (gru_block plus a simulator-generated clock, Verilator --timing) is built once per
     array, from a copy of cgrame.v whose configuration cells output 0 during reset (spec §10 change 14);
  3. test_gru_block.py loads the tanh table, W, b and h0 once, then for every step writes x, pulses
     start, waits for done and compares all B h words with h_expect: the whole rollout runs without
     the host rewriting h (spec §3.4).
Writes results/step5/regression.{json,md} (--out): per array and file, the steps, h words checked,
mismatches and the start-to-done cycles of every step. Exits 1 on any mismatch.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TB = REPO / 'tb' / 'gru_block'
GEN = REPO / 'rtl' / 'generated'
OUT = REPO / 'results' / 'step5'
WORK = Path(os.environ.get('STEP5_WORK', '/artifacts/work/step5/regression'))
SETS = ('directed', 'imagine', 'observe')
CORE_PARAMS = REPO / 'params' / 'size1m_core_params.npz'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'tb' / 'cgra_kernel'))
from golden import params as P  # noqa: E402
from run_tb import hold_config_in_reset  # noqa: E402


def vector_files():
  return [f for s in SETS for f in sorted((REPO / 'vectors' / 'size1m' / s).glob('*.npz'))]


def write_hex(task):
  vector, blocks = task
  out = WORK / 'hex' / vector.parent.name / vector.stem
  if out.exists():
    shutil.rmtree(out)
  cmd = [sys.executable, '-m', 'golden.npz2hex', str(vector), str(out), '--blocks', *map(str, blocks)]
  if vector.parent.name != 'directed':
    cmd += ['--params', str(CORE_PARAMS)]
  subprocess.run(cmd, cwd=REPO, check=True, capture_output=True)
  return out


def build(arch):
  from cocotb.runner import get_runner
  d = WORK / arch
  if d.exists():
    shutil.rmtree(d)
  (d / 'build').mkdir(parents=True)
  (d / 'cgrame_sim.v').write_text(hold_config_in_reset((GEN / arch / 'cgrame.v').read_text()))
  get_runner('verilator').build(
      sources=[REPO / 'rtl' / 'gru_params_pkg.sv', GEN / arch / 'gru_cgra_cfg_pkg.sv', d / 'cgrame_sim.v',
               GEN / arch / 'gru_array.sv', REPO / 'rtl' / 'gru_scratchpad.sv', REPO / 'rtl' / 'gru_cfg_rom.sv',
               REPO / 'rtl' / 'gru_block.sv',
               TB / 'gru_block_tb.sv'],
      hdl_toplevel='gru_block_tb', build_dir=d / 'build', always=True, timescale=('1ns', '1ps'),
      build_args=['--timing', '-Wno-fatal', '-Wno-lint', '-Wno-style', '-Wno-MULTIDRIVEN'])
  return arch


def run(task):
  arch, vector, block, hexdir = task
  from cocotb.runner import get_results, get_runner
  name = f'{vector.parent.name}__{vector.stem}__b{block}'
  d = WORK / arch / 'runs' / name
  if d.exists():
    shutil.rmtree(d)
  d.mkdir(parents=True)
  bdir = hexdir / f'block{block}'
  steps = len((bdir / 'x.hex').read_text().split()) // P.B
  res_json = d / 'result.json'
  xml = get_runner('verilator').test(
      # A fresh runner per worker: the language is given, as build() (another process) set it there.
      hdl_toplevel='gru_block_tb', hdl_toplevel_lang='verilog', test_module='test_gru_block',
      build_dir=WORK / arch / 'build', test_dir=d,
      extra_env={'GB_HEX': str(bdir), 'GB_TANH': str(hexdir / 'tanh_table.hex'), 'GB_STEPS': str(steps),
                 'GB_SV_CLOCK': '1', 'GB_RESULT_JSON': str(res_json), 'PYTHONPATH': f'{TB}:{REPO}'})
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {}
  ok = ntests == 1 and nfail == 0 and detail.get('mismatches') == 0 and detail.get('checked') == steps * P.B
  return dict(arch=arch, set=vector.parent.name, file=vector.name, block=block, steps=steps, pass_=ok,
              checked=detail.get('checked'), mismatches=detail.get('mismatches'), cycles=detail.get('cycles', []),
              first_mismatches=detail.get('first_mismatches', []))


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*')
  ap.add_argument('--blocks', type=int, nargs='*', default=[0])
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  ap.add_argument('--out', default='regression', help='results/step5/<OUT>.{json,md}')
  args = ap.parse_args()
  archs = args.arch or sorted(d.name for d in GEN.iterdir() if (d / 'manifest.json').is_file())
  files = vector_files()
  with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
    hexdirs = dict(zip(files, ex.map(write_hex, [(f, args.blocks) for f in files])))
    list(ex.map(build, archs))
    rows = list(ex.map(run, [(a, f, b, hexdirs[f]) for a in archs for f in files for b in args.blocks]))
  ok = all(r['pass_'] for r in rows)
  summary = {}
  for r in rows:
    s = summary.setdefault(r['arch'], dict(files=0, steps=0, checked=0, mismatches=0, cycles=set(), passed=True))
    s['files'] += 1
    s['steps'] += r['steps']
    s['checked'] += r['checked'] or 0
    s['mismatches'] += r['mismatches'] if r['mismatches'] is not None else 1
    s['cycles'].update(r['cycles'])
    s['passed'] &= r['pass_']
  for s in summary.values():
    s['cycles'] = sorted(s['cycles'])
  OUT.mkdir(parents=True, exist_ok=True)
  text = json.dumps(dict(pass_=ok, blocks=args.blocks, summary=summary, rows=rows), indent=1)
  (OUT / f'{args.out}.json').write_text(text.replace('"pass_"', '"pass"') + '\n')
  md = ['# gru_block regression (Step 5)', '',
        'Machine-written by `tb/gru_block/run_regression.py`: every committed vector file '
        f'(`vectors/size1m/{{{",".join(SETS)}}}/`), block(s) {", ".join(map(str, args.blocks))}, on `rtl/gru_block.sv` with '
        'each array of `rtl/generated/` (Verilator + cocotb). Each file runs all its steps as one rollout: the host '
        'loads the tanh table, W, b and h0 once, then per step writes x, pulses `start`, waits for `done` and reads h, '
        'compared with `h_expect` (golden.fixed closed loop, `golden/npz2hex.py`); h is never rewritten.', '',
        '| Array | Files | Steps | h words checked | Mismatches | Start-to-done cycles per step | Result |',
        '| --- | --- | --- | --- | --- | --- | --- |']
  for a, s in summary.items():
    md.append(f"| {a} | {s['files']} | {s['steps']} | {s['checked']} | {s['mismatches']} | "
              f"{', '.join(map(str, s['cycles']))} | {'PASS' if s['passed'] else 'FAIL'} |")
  md += ['', '| Array | Set | File | Block | Steps | Mismatches | Result |', '| --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['arch']} | {r['set']} | `{r['file']}` | {r['block']} | {r['steps']} | {r['mismatches']} | "
              f"{'PASS' if r['pass_'] else 'FAIL'} |")
  md += ['', f"**{'PASS' if ok else 'FAIL'}**", '']
  (OUT / f'{args.out}.md').write_text('\n'.join(md))
  print('\n'.join(md[:12 + len(summary)]))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
