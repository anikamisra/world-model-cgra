"""Smoke test of rtl/gru_block.sv on each array (spec §6 Step 4): one directed vector, one step, block 0.

Runs inside the wmcgra-hw container:
  python3 tb/gru_block/run_smoke.py [--arch A ...] [--vector NPZ] [--steps N] [--workers N]

For each array of rtl/generated/ (default: all):
  1. golden/npz2hex.py writes the vector's block-0 hex files (W, b, h0, x, h_expect, tanh table);
  2. Verilator builds gru_block with the array's generated files; the array is simulated from a copy
     of cgrame.v whose configuration cells output 0 while CGRA_Reset is high
     (tb/cgra_kernel/run_tb.py hold_config_in_reset, Step 3 testbench rule);
  3. cocotb (test_gru_block.py) loads the tanh table, W, b and h0 through the host port, then per
     step writes x, pulses start, waits for done and compares every h word with h_expect.
Writes results/step4/smoke.{json,md}: pass, mismatches and the start-to-done cycles of each step.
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
OUT = REPO / 'results' / 'step4'
WORK = Path(os.environ.get('STEP4_WORK', '/artifacts/work/step4/smoke'))
DEFAULT_VECTOR = REPO / 'vectors' / 'size1m' / 'directed' / '0_random_walk.npz'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'tb' / 'cgra_kernel'))
from golden import params as P  # noqa: E402
from run_tb import hold_config_in_reset  # noqa: E402


def smoke(task):
  arch, vector, steps = task
  sim = WORK / arch
  if sim.exists():
    shutil.rmtree(sim)
  sim.mkdir(parents=True)
  hexdir = sim / 'hex'
  subprocess.run([sys.executable, '-m', 'golden.npz2hex', str(vector), str(hexdir), '--blocks', '0'],
                 cwd=REPO, check=True, capture_output=True)
  (sim / 'cgrame_sim.v').write_text(hold_config_in_reset((GEN / arch / 'cgrame.v').read_text()))
  from cocotb.runner import get_results, get_runner
  runner = get_runner('verilator')
  runner.build(sources=[REPO / 'rtl' / 'gru_params_pkg.sv', GEN / arch / 'gru_cgra_cfg_pkg.sv', sim / 'cgrame_sim.v',
                        GEN / arch / 'gru_array.sv', REPO / 'rtl' / 'gru_scratchpad.sv', REPO / 'rtl' / 'gru_cfg_rom.sv',
                        REPO / 'rtl' / 'gru_block.sv'],
               hdl_toplevel='gru_block', build_dir=sim, always=True, timescale=('1ns', '1ps'),
               build_args=['-Wno-fatal', '-Wno-lint', '-Wno-style', '-Wno-MULTIDRIVEN'])
  res_json = sim / 'result.json'
  xml = runner.test(hdl_toplevel='gru_block', test_module='test_gru_block', build_dir=sim, test_dir=sim,
                    extra_env={'GB_HEX': str(hexdir / 'block0'), 'GB_TANH': str(hexdir / 'tanh_table.hex'),
                               'GB_STEPS': str(steps), 'GB_RESULT_JSON': str(res_json), 'PYTHONPATH': f'{TB}:{REPO}'})
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {}
  ok = ntests == 1 and nfail == 0 and detail.get('mismatches') == 0
  return dict(arch=arch, vector=vector.relative_to(REPO).as_posix(), steps=steps, block=0, pass_=ok, **detail)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*')
  ap.add_argument('--vector', default=str(DEFAULT_VECTOR))
  ap.add_argument('--steps', type=int, default=1)
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  args = ap.parse_args()
  archs = args.arch or sorted(d.name for d in GEN.iterdir() if (d / 'manifest.json').is_file())
  vector = Path(args.vector).resolve()
  with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
    rows = list(ex.map(smoke, [(a, vector, args.steps) for a in archs]))
  ok = all(r['pass_'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  text = json.dumps(dict(pass_=ok, rows=rows), indent=1).replace('"pass_"', '"pass"')
  (OUT / 'smoke.json').write_text(text + '\n')
  md = ['# gru_block smoke test (Step 4)', '',
        'Machine-written by `tb/gru_block/run_smoke.py`: `rtl/gru_block.sv` with each array of `rtl/generated/`, '
        'Verilator + cocotb. The host loads the tanh table, W, b and h0 of block 0, then per step writes x, pulses '
        '`start`, waits for `done` and reads h, which is compared with `h_expect` from `golden/npz2hex.py` '
        f'(golden.fixed). Cycles: from the clock edge that accepts `start` to the one that raises `done` (B = {P.B}).', '',
        '| Array | Vector | Steps | h words checked | Mismatches | Cycles per step (start to done) | Result |',
        '| --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['arch']} | `{r['vector']}` | {r['steps']} | {r.get('checked', '-')} | {r.get('mismatches', '-')} | "
              f"{', '.join(str(c) for c in r.get('cycles', [])) or '-'} | {'PASS' if r['pass_'] else 'FAIL'} |")
  md += ['', f"**{'PASS' if ok else 'FAIL'}**", '']
  (OUT / 'smoke.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
