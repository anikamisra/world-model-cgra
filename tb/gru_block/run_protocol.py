"""Host-protocol edge cases of rtl/gru_block.sv on every array (spec §3.4; make verify-step4).

Runs inside the wmcgra-hw container:  python3 tb/gru_block/run_protocol.py [--arch A ...]

test_protocol.py, on vectors/size1m/directed/0_random_walk.npz (block 0), checks per array:
  - a second start pulse and host writes to h and W while busy are ignored (step 0 stays
    bit-exact and takes the regression's cycle count from results/step5/regression.json);
  - done is a one-cycle pulse and busy is low after it;
  - consecutive steps are bit-exact;
  - a synchronous reset while busy returns to idle without touching h, and a fresh start then
    reloads the configuration and completes the step bit-exact;
  - host addresses past the map: writes ignored, reads 0.
Writes results/step4/protocol.{json,md}; exits 1 unless every check passes on every array.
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
WORK = Path(os.environ.get('STEP4_WORK', '/artifacts/work/step4')) / 'protocol'
VECTOR = REPO / 'vectors' / 'size1m' / 'directed' / '0_random_walk.npz'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'tb' / 'cgra_kernel'))
from run_tb import hold_config_in_reset  # noqa: E402


def run(task):
  arch, ref_cycles, hexdir = task
  from cocotb.runner import get_results, get_runner
  d = WORK / arch
  if d.exists():
    shutil.rmtree(d)
  (d / 'build').mkdir(parents=True)
  (d / 'cgrame_sim.v').write_text(hold_config_in_reset((GEN / arch / 'cgrame.v').read_text()))
  runner = get_runner('verilator')
  runner.build(sources=[REPO / 'rtl' / 'gru_params_pkg.sv', GEN / arch / 'gru_cgra_cfg_pkg.sv', d / 'cgrame_sim.v',
                        GEN / arch / 'gru_array.sv', REPO / 'rtl' / 'gru_scratchpad.sv', REPO / 'rtl' / 'gru_cfg_rom.sv',
                        REPO / 'rtl' / 'gru_block.sv', TB / 'gru_block_tb.sv'],
               hdl_toplevel='gru_block_tb', build_dir=d / 'build', always=True, timescale=('1ns', '1ps'),
               build_args=['--timing', '-Wno-fatal', '-Wno-lint', '-Wno-style', '-Wno-MULTIDRIVEN'])
  res_json = d / 'result.json'
  xml = runner.test(hdl_toplevel='gru_block_tb', hdl_toplevel_lang='verilog', test_module='test_protocol',
                    build_dir=d / 'build', test_dir=d,
                    extra_env={'GB_HEX': str(hexdir / 'block0'), 'GB_TANH': str(hexdir / 'tanh_table.hex'),
                               'GB_REF_CYCLES': str(ref_cycles), 'GB_SV_CLOCK': '1',
                               'GB_RESULT_JSON': str(res_json), 'PYTHONPATH': f'{TB}:{REPO}'})
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {'checks': {}, 'failures': ['no result']}
  ok = ntests == 1 and nfail == 0 and not detail['failures'] and all(detail['checks'].values())
  return dict(arch=arch, pass_=ok, **detail)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--arch', nargs='*')
  args = ap.parse_args()
  archs = args.arch or sorted(d.name for d in GEN.iterdir() if (d / 'manifest.json').is_file())
  ref = json.loads((REPO / 'results' / 'step5' / 'regression.json').read_text())['summary']
  hexdir = WORK / 'hex'
  if hexdir.exists():
    shutil.rmtree(hexdir)
  subprocess.run([sys.executable, '-m', 'golden.npz2hex', str(VECTOR), str(hexdir), '--blocks', '0'],
                 cwd=REPO, check=True, capture_output=True)
  with ProcessPoolExecutor(max_workers=len(archs)) as ex:
    rows = list(ex.map(run, [(a, ref[a]['cycles'][0], hexdir) for a in archs]))
  ok = all(r['pass_'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'protocol.json').write_text(json.dumps(dict(pass_=ok, vector=VECTOR.relative_to(REPO).as_posix(), rows=rows),
                                                indent=1).replace('"pass_"', '"pass"') + '\n')
  names = list(rows[0]['checks']) if rows and rows[0]['checks'] else []
  md = ['# gru_block host protocol (spec §3.4)', '',
        'Machine-written by `tb/gru_block/run_protocol.py` (cocotb `test_protocol.py`, Verilator) on '
        f'`{VECTOR.relative_to(REPO).as_posix()}`, block 0, against golden.fixed.', '',
        '| Check | ' + ' | '.join(r['arch'] for r in rows) + ' |', '| --- | ' + ' | '.join('---' for _ in rows) + ' |']
  for n in names:
    md.append(f'| {n} | ' + ' | '.join('PASS' if r['checks'].get(n) else 'FAIL' for r in rows) + ' |')
  md += ['', '| Array | Start-to-done cycles of steps 0, 1, 2 | Result |', '| --- | --- | --- |']
  md += [f"| {r['arch']} | {', '.join(map(str, r.get('cycles', [])))} | {'PASS' if r['pass_'] else 'FAIL'} |" for r in rows]
  md += ['', f"**{'PASS' if ok else 'FAIL'}**", '']
  (OUT / 'protocol.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0 if ok else 1


if __name__ == '__main__':
  sys.exit(main())
