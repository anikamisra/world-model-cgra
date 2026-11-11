"""Verification of the weight-stationary GRU block (fullstep/rtl/ws_gru_block.sv) with main's testbenches.

  python -m fullstep.tb.ws_block.run_ws [--only unit smoke protocol regression] [--blocks 0 1 ...] [--workers N]

  unit        ws_pwl exhaustively and ws_gate on random and corner cases (test_ws_units.py) vs golden.fixed;
  smoke       main's tb/gru_block/test_gru_block.py, one step of vectors/size1m/directed/0_random_walk.npz;
  protocol    test_ws_protocol.py (main's test_protocol.py, reset point adapted) on the same vector;
  regression  main's test_gru_block.py on every committed vector file (directed, imagine, observe) and every
              requested block: each file is one closed-loop rollout, h never rewritten, bit-exact vs h_expect.
Hex files come from main's golden/npz2hex.py (golden.fixed closed loop; real-data files with
params/size1m_core_params.npz), exactly as main's run_regression.py. Verilator + cocotb, as main.
Writes fullstep/results/ws_verify.{json,md}. Exits 1 on any failure.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RTL = REPO / 'fullstep' / 'rtl'
MAIN_TB = REPO / 'tb' / 'gru_block'
OUT = REPO / 'fullstep' / 'results'
WORK = Path(os.environ.get('WS_WORK', '/tmp/ws_work'))
SETS = ('directed', 'imagine', 'observe')
CORE_PARAMS = REPO / 'params' / 'size1m_core_params.npz'
SMOKE_VECTOR = REPO / 'vectors' / 'size1m' / 'directed' / '0_random_walk.npz'
RESET_AT = 100
# cocotb's runner passes this process's sys.path to the simulator as PYTHONPATH (extra_env cannot set it).
for _p in (REPO, MAIN_TB, HERE):
  sys.path.insert(0, str(_p))
from golden import params as P  # noqa: E402

BLOCK_SOURCES = [REPO / 'rtl' / 'gru_params_pkg.sv', RTL / 'ws_tanh_rom.sv', RTL / 'ws_ram.sv', RTL / 'ws_pe.sv',
                 RTL / 'ws_pwl.sv', RTL / 'ws_gate.sv', RTL / 'ws_gru_block.sv', HERE / 'ws_block_tb.sv']
BUILD_ARGS = ['--timing', '-Wno-fatal', '-Wno-lint', '-Wno-style']
PYPATH = f'{HERE}:{MAIN_TB}:{REPO}'


def runner():
  from cocotb.runner import get_runner
  return get_runner('verilator')


def results(xml, res_json):
  from cocotb.runner import get_results
  ntests, nfail = get_results(xml)
  detail = json.loads(res_json.read_text()) if res_json.is_file() else {}
  return ntests == 1 and nfail == 0, detail


def run_unit(name):
  d = WORK / 'unit' / name
  if d.exists():
    shutil.rmtree(d)
  d.mkdir(parents=True)
  srcs = {'pwl': [RTL / 'ws_tanh_rom.sv', RTL / 'ws_pwl.sv'],
          'gate': [RTL / 'ws_tanh_rom.sv', RTL / 'ws_pwl.sv', RTL / 'ws_gate.sv']}[name]
  top = {'pwl': 'ws_pwl', 'gate': 'ws_gate'}[name]
  r = runner()
  r.build(sources=srcs, hdl_toplevel=top, build_dir=d, always=True, timescale=('1ns', '1ps'),
          build_args=['-Wno-fatal'])
  res = d / 'result.json'
  xml = r.test(hdl_toplevel=top, test_module='test_ws_units', testcase=name, build_dir=d, test_dir=d,
               extra_env={'WS_RESULT_JSON': str(res), 'PYTHONPATH': PYPATH})
  ok, det = results(xml, res)
  return dict(test=f'unit:{name}', pass_=ok and det.get('mismatches') == 0, **det)


def build_block():
  d = WORK / 'block'
  if d.exists():
    shutil.rmtree(d)
  d.mkdir(parents=True)
  runner().build(sources=BLOCK_SOURCES, hdl_toplevel='ws_block_tb', build_dir=d, always=True,
                 timescale=('1ns', '1ps'), build_args=BUILD_ARGS)
  return d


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


def run_block(task):
  module, vector, block, hexdir, extra = task
  name = f'{module}__{vector.parent.name}__{vector.stem}__b{block}'
  d = WORK / 'runs' / name
  if d.exists():
    shutil.rmtree(d)
  d.mkdir(parents=True)
  bdir = hexdir / f'block{block}'
  steps = int(extra.get('GB_STEPS', len((bdir / 'x.hex').read_text().split()) // P.B))
  res = d / 'result.json'
  env = {'GB_HEX': str(bdir), 'GB_TANH': str(hexdir / 'tanh_table.hex'), 'GB_STEPS': str(steps),
         'GB_SV_CLOCK': '1', 'GB_RESULT_JSON': str(res), 'PYTHONPATH': PYPATH, **extra}
  xml = runner().test(hdl_toplevel='ws_block_tb', hdl_toplevel_lang='verilog', test_module=module,
                      build_dir=WORK / 'block', test_dir=d, extra_env=env)
  ok, det = results(xml, res)
  if module == 'test_gru_block':
    ok = ok and det.get('mismatches') == 0 and det.get('checked') == steps * P.B
  else:
    ok = ok and not det.get('failures') and all(det.get('checks', {}).values())
  return dict(test=module, set=vector.parent.name, file=vector.name, block=block, steps=steps, pass_=ok, **det)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--only', nargs='*', default=['unit', 'smoke', 'protocol', 'regression'])
  ap.add_argument('--blocks', type=int, nargs='*', default=[0])
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  args = ap.parse_args()
  rows = []
  with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
    if 'unit' in args.only:
      rows += list(ex.map(run_unit, ['pwl', 'gate']))
    if {'smoke', 'protocol', 'regression'} & set(args.only):
      build_block()
      smoke_hex = write_hex((SMOKE_VECTOR, [0]))
    if 'smoke' in args.only:
      rows.append(run_block(('test_gru_block', SMOKE_VECTOR, 0, smoke_hex, {'GB_STEPS': '1'})))
    ref_cycles = None
    if 'protocol' in args.only:
      ref_cycles = (rows[-1]['cycles'][0] if rows and rows[-1].get('cycles') else 815)
      rows.append(run_block(('test_ws_protocol', SMOKE_VECTOR, 0, smoke_hex,
                             {'GB_REF_CYCLES': str(ref_cycles), 'GB_RESET_AT': str(RESET_AT)})))
    if 'regression' in args.only:
      files = [f for s in SETS for f in sorted((REPO / 'vectors' / 'size1m' / s).glob('*.npz'))]
      hexdirs = dict(zip(files, ex.map(write_hex, [(f, args.blocks) for f in files])))
      rows += list(ex.map(run_block, [('test_gru_block', f, b, hexdirs[f], {}) for f in files for b in args.blocks]))
  ok = all(r['pass_'] for r in rows)
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'ws_verify.json').write_text(json.dumps(dict(pass_=ok, blocks=args.blocks, rows=rows), indent=1)
                                      .replace('"pass_"', '"pass"') + '\n')
  write_md(rows, args.blocks, ok)
  return 0 if ok else 1


def write_md(rows, blocks, ok):
  units = [r for r in rows if r['test'].startswith('unit:')]
  smoke = [r for r in rows if r['test'] == 'test_gru_block' and r.get('steps') == 1 and r['file'] == SMOKE_VECTOR.name
           and r['set'] == 'directed' and len(r.get('cycles', [])) == 1]
  proto = [r for r in rows if r['test'] == 'test_ws_protocol']
  reg = [r for r in rows if r['test'] == 'test_gru_block' and r not in smoke[:1]]
  md = ['# Weight-stationary GRU block: verification', '',
        '<!-- Written by fullstep/tb/ws_block/run_ws.py. Do not edit. -->', '',
        '`fullstep/rtl/ws_gru_block.sv` with Verilator + cocotb. Block tests are main\'s own testbenches '
        '(`tb/gru_block/test_gru_block.py` unchanged; `test_ws_protocol.py` = main\'s `test_protocol.py` with the reset '
        f'moved to cycle {RESET_AT}) on main\'s vectors and hex files (`golden/npz2hex.py`, golden.fixed closed loop).', '']
  if units:
    md += ['## Units', '', '| unit | inputs checked | mismatches | result |', '|---|---|---|---|']
    for r in units:
      md.append(f"| {r['test'][5:]} | {r.get('checked', '-'):,} | {r.get('mismatches', '-')} | "
                f"{'PASS' if r['pass_'] else 'FAIL'} |")
    md.append('')
  if smoke:
    r = smoke[0]
    md += ['## Smoke', '', f"`{r['set']}/{r['file']}`, block 0, 1 step: {r.get('checked')} h words, "
           f"{r.get('mismatches')} mismatches, **{r['cycles'][0]} cycles** start to done: "
           f"{'PASS' if r['pass_'] else 'FAIL'}", '']
  if proto:
    r = proto[0]
    md += ['## Host protocol', '', '| check | result |', '|---|---|']
    for k, v in r.get('checks', {}).items():
      md.append(f"| {k} | {'PASS' if v else 'FAIL'} |")
    md += ['', f"Cycles per step: {', '.join(map(str, r.get('cycles', [])))}", '']
  if reg:
    sets = {}
    for r in reg:
      s = sets.setdefault(r['set'], dict(files=set(), runs=0, steps=0, checked=0, mismatches=0, cycles=set(), ok=True))
      s['files'].add(r['file'])
      s['runs'] += 1
      s['steps'] += r['steps']
      s['checked'] += r.get('checked') or 0
      s['mismatches'] += r.get('mismatches') if r.get('mismatches') is not None else 1
      s['cycles'].update(r.get('cycles', []))
      s['ok'] &= r['pass_']
    md += ['## Regression', '', f"Blocks: {', '.join(map(str, blocks))}. Each run is one file's closed-loop rollout "
           'on one block; h is never rewritten by the host.', '',
           '| set | files | runs | block steps | h words checked | mismatches | cycles per step | result |',
           '|---|---|---|---|---|---|---|---|']
    tot = dict(runs=0, steps=0, checked=0, mismatches=0)
    for k, s in sets.items():
      md.append(f"| {k} | {len(s['files'])} | {s['runs']} | {s['steps']:,} | {s['checked']:,} | {s['mismatches']} | "
                f"{', '.join(map(str, sorted(s['cycles'])))} | {'PASS' if s['ok'] else 'FAIL'} |")
      for t in tot:
        tot[t] += s[t]
    md.append(f"| **total** | | {tot['runs']} | {tot['steps']:,} | {tot['checked']:,} | {tot['mismatches']} | | "
              f"**{'PASS' if all(s['ok'] for s in sets.values()) else 'FAIL'}** |")
    md.append('')
  md += [f"**{'PASS' if ok else 'FAIL'}**", '']
  (OUT / 'ws_verify.md').write_text('\n'.join(md))
  print('\n'.join(md))


if __name__ == '__main__':
  sys.exit(main())
