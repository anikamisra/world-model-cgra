"""Map the Step 3 kernels with CGRA-ME and write results/step3/mapping.{csv,md} (spec §6 Step 3).

Runs inside the wmcgra-hw container:
  scripts/hw.sh python3 cgra/map.py [--jobs-file F] [--only REGEX] [--workers N] [--no-tb] [--check]

The job list is cgra/mappings.yaml: one row of mapping.csv per kernel x architecture x mapper x II;
every listed mapping must succeed and pass its testbench. cgra/attempts.yaml (`base:` mappings.yaml,
`out: attempts`) lists configurations that were tried and are reported but not required to map
(lower IIs, ADRES, ILP mappers, the unsplit gate) -> results/step3/attempts.{csv,md}.
--check regenerates every job and compares with the committed CSV and DFGs, ignoring map time
(make verify-step3); it writes nothing. --only REGEX runs the matching jobs and writes nothing (with
--check, it compares just those). A mapping whose Verilog or bitstream generation fails is a failure.
For each job:
  1. the kernel's DFG: our C kernels go through CGRA-ME's C->DFG flow with the InstCombine-free
     pipeline (results/step0/cgrame_capabilities.md §2); `custom_ops` kernels (specialized
     architecture) are compiled with -DGRU_CUSTOM_OPS and lowered by cgra/lower_ops.py; CGRA-ME's
     bundled benchmarks use their shipped pre-generated DFG. DFGs are copied to results/step3/dfg/;
  2. `cgrame ... -m MAPPER -i II -o mapping.dot` (ClusteredMapper is seeded and deterministic;
     the ILP mappers need a Gurobi license and are skipped with a notice without one, spec §10
     change 5);
  3. on success, the array Verilog (--gen-verilog) and the bitstream configurator (--gen-testbench);
  4. utilization from mapping.dot and the MRRG (--print-mrrg): ALU slots, memory-port slots and
     routing nodes used, out of the MRRG's (every context counts);
  5. the functional testbench (tb/cgra_kernel/run_tb.py) where the job defines one.
Work directories: $CGRAME_WORK (default /artifacts/work/step3/<job>).
"""
import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / 'results' / 'step3'
WORK = Path(os.environ.get('CGRAME_WORK', '/artifacts/work/step3'))
CGRAME_BUILD = Path(os.environ.get('CGRAME_BUILD', '/artifacts/cgra-me-x86_64'))
# InstCombine-free optimization pipeline (results/step0/probes/ir_probe.json, no_instcombine_pipeline).
PIPELINE = ('globalopt,function(sroa,mem2reg,early-cse,simplifycfg,loop-simplify,lcssa,'
            'loop-mssa(loop-rotate,licm),indvars,gvn,dce,adce,simplifycfg)')
ILP_MAPPERS = {'ILPMapper', 'ILPHeuristicMapper', 'BothSmallTimeThenHeurFullTime'}
CSV_FIELDS = ['kernel', 'arch', 'arch_opts', 'mapper', 'ii', 'status', 'ops', 'consts', 'mem_ops',
              'alu_util', 'mem_util', 'routing_util', 'bitstream_bits', 'map_time_s', 'testbench',
              'kernel_cycles']


def sh(cmd, cwd, log):
  with open(log, 'w') as f:
    return subprocess.run(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT).returncode


def license_present():
  return Path(os.environ.get('GRB_LICENSE_FILE', '/opt/gurobi/gurobi.lic')).is_file()


def make_dfg(name, spec, dest):
  """DFG for one kernel -> dest (graph_loop.dot)."""
  dest.parent.mkdir(parents=True, exist_ok=True)
  if 'pregen' in spec:  # CGRA-ME bundled benchmark: its shipped DFG
    shutil.copy(CGRAME_BUILD / spec['pregen'], dest)
    return
  src = REPO / spec['src']
  d = dest.parent / 'build'
  if d.exists():
    shutil.rmtree(d)
  d.mkdir()
  c = d / f'{name}.c'
  shutil.copy(src, c)
  inc = ['-I', str(src.parent), '-I', str(REPO / 'cgra' / 'kernels')]
  if spec.get('custom_ops'):  # specialized architecture: macros -> markers -> act16/rsat16
    inc.append('-DGRU_CUSTOM_OPS')
  lib = CGRAME_BUILD / 'build' / 'lib' / 'llvm-pass-dfggen.so'
  steps = [
      ['python3', str(CGRAME_BUILD / 'build' / 'script' / 'LoopParser.py'), c.name, f'{name}.tagged.c', f'{name}.tag'],
      ['clang', '-O0', '-Xclang', '-disable-O0-optnone', '-fno-discard-value-names', '-fno-vectorize', '-fno-slp-vectorize',
       '-fno-unroll-loops', *inc, '-emit-llvm', '-c', f'{name}.tagged.c', '-o', 'l0.bc'],
      ['opt', f'-passes={PIPELINE}', 'l0.bc', '-o', 'l1.bc'],
      ['opt', 'l1.bc', '-o', '/dev/null', '--load', str(lib), '--load-pass-plugin', str(lib),
       '--passes=dfg-out', '-loop-tags', 'loop', '--in-tag-pairs', f'{name}.tag'],
  ]
  for i, cmd in enumerate(steps):
    if sh(cmd, d, d / f'step{i}.log') != 0:
      raise RuntimeError(f'DFG generation for {name} failed at step {i}: {(d / f"step{i}.log").read_text()[-500:]}')
  if spec.get('custom_ops'):
    r = subprocess.run(['python3', str(REPO / 'cgra' / 'lower_ops.py'), str(d / 'graph_loop.dot'), str(dest)],
                       capture_output=True, text=True, check=True)
    (dest.parent / 'lowered.txt').write_text(r.stdout)
  else:
    shutil.copy(d / 'graph_loop.dot', dest)


MRRG_CLASSES = {'fu': 'alu', 'mem': 'mem', 'const': 'const', 'io': 'io'}


def mrrg_totals(arch_args, ii, work, cache_dir):
  """Node counts per class of the architecture's MRRG at this II.

  Cached per arch and II for one map.py run only (cache_dir is per run, so a rebuilt CGRA-ME or
  architecture is never served stale counts). Parallel workers may compute the same entry; each
  prints the MRRG into its own work directory and the cache file is replaced atomically.
  """
  key = re.sub(r'\W+', '_', ' '.join(arch_args)) + f'_ii{ii}'
  cache = cache_dir / f'{key}.json'
  if cache.is_file():
    return json.loads(cache.read_text())
  cache_dir.mkdir(parents=True, exist_ok=True)
  txt = work / 'mrrg.dot'
  sh(['cgrame', *arch_args, '-i', str(ii), '--print-mrrg', str(txt), '-g', str(work / 'graph.dot'),
      '--exit-after-optimizing-dfg'], work, work / 'mrrg.log')
  if not txt.is_file():
    raise RuntimeError(f'--print-mrrg failed: {(work / "mrrg.log").read_text(errors="replace")[-300:]}')
  nodes = set(re.findall(r'"(\d+:[^"]+)"', txt.read_text()))
  totals = {'alu': 0, 'mem': 0, 'const': 0, 'io': 0, 'routing': 0}
  for n in nodes:
    totals[MRRG_CLASSES.get(n.rsplit('.', 1)[-1], 'routing')] += 1
  tmp = cache.with_name(f'{cache.name}.{os.getpid()}')
  tmp.write_text(json.dumps(totals))
  os.replace(tmp, cache)
  txt.unlink()
  return totals


def mapping_usage(mapping_dot):
  text = mapping_dot.read_text()
  used = {'alu': set(), 'mem': set(), 'const': set(), 'io': set(), 'routing': set()}
  for name, cycle, kind in re.findall(r'name="([^"]+)", cycle=(\d+), maps_to_(op|val)=', text):
    cls = MRRG_CLASSES.get(name.rsplit('.', 1)[-1], 'routing') if kind == 'op' else 'routing'
    used[cls].add((cycle, name))
  return {k: len(v) for k, v in used.items()}


def job_id(job):
  """Work-directory name of a job: kernel__arch__mapper__iiN[__<opt><value>...]."""
  return (f"{job['kernel']}__{job['arch']}__{job['mapper']}__ii{job['ii']}"
          + ''.join(f'__{k}{v}' for k, v in sorted(job.get('mapper_opts', {}).items())))


def run_job(job, specs):
  kname, arch, mapper, ii = job['kernel'], job['arch'], job['mapper'], job['ii']
  jid = job_id(job)
  kspec, aspec = specs['kernels'][kname], specs['archs'][arch]
  arch_args = ['-c', aspec['id'], '--arch-opts', aspec['opts']]
  row = dict(kernel=kname, arch=arch, arch_opts=f"{aspec['id']} {aspec['opts']}", mapper=mapper, ii=ii,
             status='', testbench='-', kernel_cycles='')
  work = WORK / jid
  if work.exists():
    shutil.rmtree(work)
  work.mkdir(parents=True)
  dfg = WORK / 'dfg' / kname / 'graph_loop.dot'
  shutil.copy(dfg, work / 'graph.dot')
  final = work / 'final.dot'
  sh(['cgrame', *arch_args, '-i', str(ii), '-g', 'graph.dot', '--print-final-dfg', str(final),
      '--exit-after-optimizing-dfg'], work, work / 'final.log')
  ops = re.findall(r'opcode=(\w+)', final.read_text()) if final.is_file() else []
  row.update(ops=sum(o not in ('const', 'input', 'output') for o in ops), consts=ops.count('const'),
             mem_ops=sum(o in ('load', 'store') for o in ops))
  if mapper in ILP_MAPPERS and not license_present():
    row['status'] = 'skipped (no Gurobi license)'
    return row
  opts = dict(specs.get('mapper_opts', {}).get(mapper, {}), **job.get('mapper_opts', {}))
  cmd = ['cgrame', *arch_args, '-i', str(ii), '-m', mapper, '-t', str(job.get('timeout_s', specs['timeout_s'])),
         '-g', 'graph.dot', '-o', 'mapping.dot']
  if opts:
    # CGRA-ME's option keys are <Mapper>.<option>; unprefixed overrides are silently ignored.
    cmd += ['--mapper-opts', ' '.join(f'{mapper}.{k}={v}' for k, v in opts.items())]
  if 'fixed_ports' in job:
    shutil.copy(REPO / job['fixed_ports'], work / 'fixed_ports.txt')
    cmd += ['--fixed-ports', 'fixed_ports.txt']
  t0 = time.time()
  rc = sh(cmd, work, work / 'map.log')
  log = (work / 'map.log').read_text(errors='replace')
  m = re.search(r'Mapping Time: ([0-9.]+)', log)
  row['map_time_s'] = round(float(m.group(1)) if m else time.time() - t0, 1)
  if rc != 0 or 'Mapping Success: 1' not in log:
    err = re.search(r'what\(\):\s*(.*)', log)
    row['status'] = 'failed' + (f": {err.group(1).strip()[:80]}" if err else (' (timeout)' if 'Mapping Timeout: 1' in log else ''))
    return row
  row['status'] = 'mapped'
  (work / 'rtl').mkdir()
  sh(['cgrame', *arch_args, '-i', str(ii), '--gen-verilog', 'rtl'], work, work / 'genv.log')
  sh(['cgrame', *arch_args, '-i', str(ii), '-g', 'graph.dot', '-l', 'mapping.dot', '--gen-testbench'],
     work, work / 'gentb.log')
  tb = (work / 'testbench.v').read_text() if (work / 'testbench.v').is_file() else ''
  bits = re.search(r'TOTAL_NUM_BITS = (\d+)', tb)
  row['bitstream_bits'] = int(bits.group(1)) if bits else ''
  if not (work / 'rtl' / 'cgrame.v').is_file():
    row['status'] = 'mapped, but --gen-verilog failed'
  elif not bits:
    row['status'] = 'mapped, but --gen-testbench failed'
  totals, used = mrrg_totals(arch_args, ii, work, Path(specs['_mrrg_cache'])), mapping_usage(work / 'mapping.dot')
  row['alu_util'] = round(used['alu'] / totals['alu'], 4) if totals['alu'] else ''
  row['mem_util'] = round(used['mem'] / totals['mem'], 4) if totals['mem'] else ''
  row['routing_util'] = round(used['routing'] / totals['routing'], 4) if totals['routing'] else ''
  (work / 'usage.json').write_text(json.dumps(dict(used=used, totals=totals), indent=1))
  if 'tb' in kspec and job.get('tb', True) and specs.get('_run_tb', True) and (work / 'rtl' / 'cgrame.v').is_file():
    r = subprocess.run(['python3', str(REPO / 'tb' / 'cgra_kernel' / 'run_tb.py'), str(work),
                        kspec.get('case', kname), str(ii)],
                       capture_output=True, text=True)
    try:
      res = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
      res = {'pass': False, 'error': (r.stderr or r.stdout)[-300:]}
    (work / 'tb_result.json').write_text(json.dumps(res, indent=1))
    row['testbench'] = 'PASS' if res.get('pass') else 'FAIL'
    row['kernel_cycles'] = res.get('kernel_cycles', '')
  return row


def run_jobs(jobs, specs, workers):
  """run_job over jobs in parallel (also used by rtl/gen_rtl.py), with an MRRG cache private to this call."""
  specs = dict(specs, _mrrg_cache=str(WORK / 'mrrg' / f'run{os.getpid()}'))
  try:
    with ProcessPoolExecutor(max_workers=max(1, workers)) as ex:
      return list(ex.map(run_job, jobs, [specs] * len(jobs)))
  finally:
    shutil.rmtree(specs['_mrrg_cache'], ignore_errors=True)


def load_specs(path):
  """A jobs file; one with `base:` takes timeout_s, mapper_opts, kernels and archs from that file."""
  specs = yaml.safe_load(Path(path).read_text())
  if 'base' in specs:
    base = yaml.safe_load((REPO / specs['base']).read_text())
    for k in ('timeout_s', 'mapper_opts', 'kernels', 'archs'):
      specs.setdefault(k, base[k])
  return specs


def as_csv_rows(rows):
  """Rows as csv.DictReader returns them (strings), for comparing with a committed CSV."""
  buf = io.StringIO()
  w = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction='ignore')
  w.writeheader()
  w.writerows(rows)
  return list(csv.DictReader(io.StringIO(buf.getvalue())))


def check_against(rows, committed_csv, partial=False):
  """Differences between regenerated rows and the committed CSV, ignoring map_time_s.

  partial (--only): compare only the committed rows of the regenerated jobs.
  """
  old = list(csv.DictReader(open(committed_csv)))
  new = as_csv_rows(rows)
  key = lambda r: (r['kernel'], r['arch_opts'], r['mapper'], r['ii'])  # noqa: E731
  if partial:
    keys = {key(r) for r in new}
    old = [r for r in old if key(r) in keys]
  diffs = []
  if [key(r) for r in old] != [key(r) for r in new]:
    diffs.append(f'job list differs: committed {[key(r) for r in old]} vs regenerated {[key(r) for r in new]}')
  for a, b in zip(old, new):
    if b['status'].startswith('skipped'):  # ILP row without a Gurobi license (spec §10 change 5)
      print(f'NOTE {"/".join(key(a))}: not verified ({b["status"]})')
      continue
    for f in CSV_FIELDS:
      if f != 'map_time_s' and a.get(f) != b.get(f):
        diffs.append(f'{"/".join(key(a))}: {f} committed {a.get(f)!r}, regenerated {b.get(f)!r}')
  return diffs


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--jobs-file', default=str(REPO / 'cgra' / 'mappings.yaml'))
  ap.add_argument('--only', default='', help='regex over kernel__arch__mapper__iiN; partial runs write no results '
                  '(with --check: compare the selected jobs only)')
  ap.add_argument('--workers', type=int, default=os.cpu_count())
  ap.add_argument('--no-tb', action='store_true', help='skip the functional testbenches')
  ap.add_argument('--check', action='store_true',
                  help='regenerate every job and compare with the committed results (map time ignored); writes nothing')
  args = ap.parse_args()
  specs = load_specs(args.jobs_file)
  specs['_run_tb'] = not args.no_tb
  specs['_jobs_file'] = os.path.relpath(Path(args.jobs_file).resolve(), REPO)
  out_name = specs.get('out', 'mapping')
  require_success = specs.get('require_success', True)
  jobs = [j for j in specs['jobs']
          if re.search(args.only, f"{j['kernel']}__{j['arch']}__{j['mapper']}__ii{j['ii']}")]
  (OUT / 'dfg').mkdir(parents=True, exist_ok=True)
  diffs = []
  for kname in sorted({j['kernel'] for j in jobs}):
    dest = WORK / 'dfg' / kname / 'graph_loop.dot'
    make_dfg(kname, specs['kernels'][kname], dest)
    committed = OUT / 'dfg' / f'{kname}.dot'
    if args.check:
      if not committed.is_file() or committed.read_bytes() != dest.read_bytes():
        diffs.append(f'DFG {kname}: regenerated graph differs from results/step3/dfg/{kname}.dot')
    elif not args.only:
      shutil.copy(dest, committed)
  rows = run_jobs(jobs, specs, args.workers)
  for r in rows:
    print(json.dumps(r), flush=True)
  ok = all(r['status'] == 'mapped' or r['status'].startswith('skipped') for r in rows) and \
      all(r['testbench'] in ('PASS', '-') for r in rows)
  if args.check:
    diffs += check_against(rows, OUT / f'{out_name}.csv', partial=bool(args.only))
    for d in diffs:
      print('DIFF', d)
    print(f'map.py --check: {len(rows)} jobs, {len(diffs)} differences from results/step3/{out_name}.csv'
          + (' (selected jobs only)' if args.only else '')
          + ('' if ok or not require_success else '; some listed mappings failed'))
    return 0 if not diffs and (ok or not require_success) else 1
  if args.only:
    print(f'partial run (--only): results/step3/{out_name}.csv and the DFGs not written')
    return 0 if ok or not require_success else 1
  with open(OUT / f'{out_name}.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction='ignore')
    w.writeheader()
    w.writerows(rows)
  write_md(rows, specs, out_name)
  return 0 if ok or not require_success else 1


def write_md(rows, specs, out_name):
  md = [f"# {specs.get('title', 'CGRA-ME mappings (Step 3)')}", '',
        f"Machine-written by `cgra/map.py` from `{specs['_jobs_file']}` (CGRA-ME 2.0.1 with `cgra/cgra-me.patch`). "
        'Utilization counts every context of the MRRG: ALU = PE function units, mem = memory-port units, '
        'routing = routing nodes. Kernel cycles: measured in the functional testbench, array cycles from '
        'release to the first drain-marker store, minus II.', '',
        '| Kernel | Architecture | Mapper | II | Status | Ops / consts / mem ops | ALU util | Mem util | Routing util | Bitstream bits | Map time (s) | Testbench | Kernel cycles |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    pct = lambda v: f'{100 * v:.1f}%' if isinstance(v, float) else '-'  # noqa: E731
    md.append(f"| {r['kernel']} | {r['arch_opts']} | {r['mapper']} | {r['ii']} | {r['status']} | "
              f"{r.get('ops', '')} / {r.get('consts', '')} / {r.get('mem_ops', '')} | {pct(r.get('alu_util'))} | "
              f"{pct(r.get('mem_util'))} | {pct(r.get('routing_util'))} | {r.get('bitstream_bits', '')} | "
              f"{r.get('map_time_s', '')} | {r['testbench']} | {r.get('kernel_cycles', '')} |")
  md.append('')
  (OUT / f'{out_name}.md').write_text('\n'.join(md))


if __name__ == '__main__':
  sys.exit(main())
