"""Map the Step 7 kernels (dyn/dynhid0) with CGRA-ME on main's arrays and simulate every mapping.

Runs inside the wmcgra-hw container:
  scripts/hw.sh python3 explore/dynhid0/explore.py [--workers N] [--only REGEX] [--check]

Step 7 is a theoretical exploration, not part of the GRU kernel's spec: it asks whether the layer in
front of the GRU maps onto the same three arrays, unchanged. It reuses main's flow by import
(cgra/map.py): the C -> DFG pipeline (with -DGRU_CUSTOM_OPS and cgra/lower_ops.py for `custom_ops`
kernels), the seeded ClusteredMapper call, Verilog and bitstream generation, and the utilization count.
The job list is explore/dynhid0/jobs.yaml. Unlike cgra/mappings.yaml, a job that fails or times out is a
result, not an error: the sweep records which kernel maps on which array at which II. A job with
`ii: auto` is tried from its lower bound (operations per PE and memory accesses per port) upward until
it maps or passes `max_ii`; every attempt is a row. Every mapping is simulated (run_tb.py: the generated
RTL in Verilator against the natively compiled kernel, random operands).

Without options: every job, written to results/step7/dynhid0_map.{csv,md} and the DFGs to
results/step7/dfg/ (scripts/reproduce.sh --full; tens of minutes).
--check (make verify-step7): regenerates the DFGs and every committed row whose status is `mapped`, at
its II, with its RTL test, and compares them with the committed CSV (map time ignored); writes nothing.
Failed and timed-out rows are not re-run: they are search outcomes that depend on the time limit and the
machine (as main's attempts.yaml rows, which only reproduce --full regenerates).
--only REGEX (over kernel__arch__iiN) runs the matching jobs, prints their rows and writes nothing.
Work directories: /artifacts/work/step7/<job> (main's Step 3 uses /artifacts/work/step3).
"""
import argparse
import csv
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[2]
HERE = REPO / 'explore' / 'dynhid0'
OUT = REPO / 'results' / 'step7'
sys.path.insert(0, str(REPO / 'cgra'))
import map as cm  # noqa: E402  (main's mapping driver)

cm.WORK = cm.WORK.parent / 'step7'   # run_job and make_dfg read the module global at call time
FIELDS = cm.CSV_FIELDS + ['inputs', 'outputs', 'macs_per_iter', 'iterations', 'cfg_cycles', 'pes', 'ports']


def dfg_ops(kernel):
  return re.findall(r'opcode=(\w+)', (cm.WORK / 'dfg' / kernel / 'graph_loop.dot').read_text())


def run_tb(job, row, case):
  p = subprocess.run([sys.executable, str(HERE / 'run_tb.py'), str(cm.WORK / cm.job_id(job)), case, str(job['ii'])],
                     capture_output=True, text=True)
  try:
    res = json.loads(p.stdout.strip().splitlines()[-1])
  except (IndexError, json.JSONDecodeError):
    res = {'pass': False, 'error': (p.stderr or p.stdout)[-300:]}
  (cm.WORK / cm.job_id(job) / 'tb_result.json').write_text(json.dumps(res, indent=1))
  row.update(testbench='PASS' if res.get('pass') else 'FAIL', kernel_cycles=res.get('kernel_cycles', ''),
             cfg_cycles=res.get('cfg_cycles', ''), iterations=res.get('iterations', ''))


def attempt(job, specs):
  """One job, or for `ii: auto` the ascending II search. Returns the rows of every attempt."""
  kspec = specs['kernels'][job['kernel']]
  ops = dfg_ops(job['kernel'])
  n_mem = sum(o in ('load', 'store') for o in ops)
  n_pe = sum(o not in ('const', 'input', 'output', 'phi', 'br', 'icmp', 'load', 'store') for o in ops)
  tot = specs['_totals'][job['arch']]
  if job['ii'] == 'auto':
    lo = max(1, math.ceil(n_pe / tot['alu']), math.ceil(n_mem / tot['mem']))
    iis = range(lo, job.get('max_ii', specs.get('max_ii', 8)) + 1)
  else:
    iis = [job['ii']]
  rows = []
  for ii in iis:
    j = dict(job, ii=ii)
    r = cm.run_job(j, specs)
    r.update(inputs=ops.count('input') - 3, outputs=ops.count('output'), macs_per_iter=kspec.get('macs', ''),
             pes=tot['alu'], ports=tot['mem'])
    if kspec.get('case') and r['status'] == 'mapped':
      run_tb(j, r, kspec['case'])
    rows.append(r)
    if r['status'] == 'mapped':
      break
  return rows


def as_csv_rows(rows):
  buf = io.StringIO()
  w = csv.DictWriter(buf, fieldnames=FIELDS, extrasaction='ignore')
  w.writeheader()
  w.writerows(rows)
  return list(csv.DictReader(io.StringIO(buf.getvalue())))


def key(r):
  return (r['kernel'], r['arch'], str(r['ii']))


def check_jobs(specs):
  """The committed mapped rows as fixed-II jobs (each from the job of jobs.yaml that produced it)."""
  jobs = []
  for r in csv.DictReader(open(OUT / 'dynhid0_map.csv')):
    if r['status'] != 'mapped':
      continue
    src = [j for j in specs['jobs'] if j['kernel'] == r['kernel'] and j['arch'] == r['arch']
           and (str(j['ii']) == r['ii'] or j['ii'] == 'auto')]
    if not src:
      raise SystemExit(f'explore.py --check: no job in jobs.yaml produces the committed row {key(r)}')
    jobs.append(dict(src[0], ii=int(r['ii'])))
  return jobs


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--jobs-file', default=str(HERE / 'jobs.yaml'))
  ap.add_argument('--only', default='', help='regex over kernel__arch__iiN; prints the rows, writes nothing')
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  ap.add_argument('--check', action='store_true',
                  help='re-run the committed mapped rows and compare with results/step7 (map time ignored); writes nothing')
  args = ap.parse_args()
  specs = yaml.safe_load(Path(args.jobs_file).read_text())
  specs['_run_tb'] = False            # main's GRU testbench does not know these kernels (run_tb above does)
  specs['_mrrg_cache'] = str(cm.WORK / 'mrrg' / f'run{os.getpid()}')
  jobs = check_jobs(specs) if args.check else specs['jobs']
  jobs = [j for j in jobs if re.search(args.only, f"{j['kernel']}__{j['arch']}__ii{j['ii']}")]
  diffs = []
  for k in sorted({j['kernel'] for j in jobs}):
    dest = cm.WORK / 'dfg' / k / 'graph_loop.dot'
    cm.make_dfg(k, specs['kernels'][k], dest)
    committed = OUT / 'dfg' / f'{k}.dot'
    if args.check:
      if not committed.is_file() or committed.read_bytes() != dest.read_bytes():
        diffs.append(f'DFG {k}: regenerated graph differs from results/step7/dfg/{k}.dot')
    elif not args.only:
      committed.parent.mkdir(parents=True, exist_ok=True)
      shutil.copy(dest, committed)
  # PEs and memory ports of each array (its MRRG at one context), counted once, before the workers start
  specs['_totals'] = {}
  for a in sorted({j['arch'] for j in jobs}):
    work = cm.WORK / 'bounds' / a
    work.mkdir(parents=True, exist_ok=True)
    shutil.copy(cm.WORK / 'dfg' / jobs[0]['kernel'] / 'graph_loop.dot', work / 'graph.dot')
    aspec = specs['archs'][a]
    specs['_totals'][a] = cm.mrrg_totals(['-c', aspec['id'], '--arch-opts', aspec['opts']], 1, work,
                                         Path(specs['_mrrg_cache']))
  rows = []
  try:
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as ex:
      for rs in ex.map(attempt, jobs, [specs] * len(jobs)):
        for r in rs:
          print(json.dumps(r), flush=True)
        rows += rs
  finally:
    shutil.rmtree(specs['_mrrg_cache'], ignore_errors=True)
  if args.check:
    old = {key(r): r for r in csv.DictReader(open(OUT / 'dynhid0_map.csv'))}
    for b in as_csv_rows(rows):
      a = old[key(b)]
      diffs += [f"{'/'.join(key(a))}: {f} committed {a.get(f)!r}, regenerated {b.get(f)!r}"
                for f in FIELDS if f != 'map_time_s' and a.get(f) != b.get(f)]
    for d in diffs:
      print('DIFF', d)
    print(f'explore.py --check: {len(rows)} mapped rows re-run with their RTL tests, {len(diffs)} differences '
          'from results/step7/dynhid0_map.csv' + (' (selected rows only)' if args.only else ''))
    return 1 if diffs else 0
  if args.only:
    print('partial run (--only): results/step7 not written')
    return 0
  OUT.mkdir(parents=True, exist_ok=True)
  with open(OUT / 'dynhid0_map.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
  write_md(rows, specs, args.jobs_file)
  return 0


def write_md(rows, specs, jobs_file):
  pct = lambda v: f'{100 * v:.0f}%' if isinstance(v, float) else '-'  # noqa: E731
  md = [f"# {specs['title']}", '',
        f'Machine-written by `explore/dynhid0/explore.py` from `{os.path.relpath(jobs_file, REPO)}`. CGRA-ME 2.0.1 with '
        f"`cgra/cgra-me.patch`, ClusteredMapper (seed 10), {specs['timeout_s']} s per attempt unless the job sets its own. "
        'A failed or timed-out attempt is a result of the sweep; a longer search might still map it. PE and port use '
        'count every context. RTL test: the mapping simulated on the array CGRA-ME generates for it (Verilator), '
        'with random operands, against the same C compiled natively; there is no fixed-point golden model of this '
        'layer. Kernel cycles: array cycles from release until the result is complete (output pins settled, or the '
        'first drain store minus II), for the stated number of loop iterations (dummy included).', '',
        '| kernel | architecture | PEs / ports | II | status | PE ops / memory ops | in / out pins | PE use | port use | '
        'bitstream bits | map time (s) | RTL test | iterations | kernel cycles |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['kernel']} | {r['arch']} | {r['pes']} / {r['ports']} | {r['ii']} | {r['status']} | "
              f"{r.get('ops', 0) - r.get('mem_ops', 0)} / {r.get('mem_ops', '')} | {r['inputs']} / {r['outputs']} | "
              f"{pct(r.get('alu_util'))} | {pct(r.get('mem_util'))} | {r.get('bitstream_bits', '')} | "
              f"{r.get('map_time_s', '')} | {r['testbench']} | {r.get('iterations', '')} | {r.get('kernel_cycles', '')} |")
  (OUT / 'dynhid0_map.md').write_text('\n'.join(md) + '\n')


if __name__ == '__main__':
  sys.exit(main())
