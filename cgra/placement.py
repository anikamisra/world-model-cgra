"""Where each scheduled kernel's operations run on its array (the Step 3 mappings).

Runs inside the wmcgra-hw container after cgra/map.py has mapped the jobs (it reads their work
directories):  scripts/hw.sh python3 cgra/placement.py [--check]

For every array of rtl/generated/ and every kernel of its schedule (manifest.json `kernels`: the
listed Step 3 job), it reads CGRA-ME's mapping.dot (the MRRG node each DFG op and value occupies,
per context) and final.dot (each op's opcode), and writes results/step3/placement.{json,md}:
  per PE, memory port and IO pin: the ops placed on it as [context, unit, opcode] (constants are
  only counted), and whether it carries routed values;
  per kernel: the number of ops (equal to mapping.csv's `ops`, checked), PEs that compute, PEs
  that only route or hold constants, and the memory ports and IO pins used;
  `ops` (op -> [cell, context, unit, opcode]) and `edges` ([producer, consumer, operand], from
  final.dot, constants left out): the placed dataflow graph, so a path through the array can be
  traced (the slides draw one iteration of gru_mac).
A context is a cycle within the kernel's II: each FU runs at most one op per context.
--check compares with the committed files and writes nothing (make verify-step3).
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'cgra'))
import map as cgramap  # noqa: E402  (cgra/map.py: WORK, job ids)

OUT = REPO / 'results' / 'step3'
GEN = REPO / 'rtl' / 'generated'
NODE = re.compile(r'name="([^"]+)", cycle=(\d+), maps_to_(op|val)=("?)([^",\]]+)\4')
OPCODE = re.compile(r'^\s*"?([^"\s\[]+)"?\s*\[opcode=(\w+)', re.M)
EDGE = re.compile(r'^\s*"?([^"\s]+)"?\s*->\s*"?([^"\s\[]+)"?\s*\[operand=(\w+)', re.M)
NOT_OPS = ('const', 'input', 'output')  # mapping.csv's `ops` excludes these


def placement(job):
  work = cgramap.WORK / job
  final = (work / 'final.dot').read_text()
  opcode = dict(OPCODE.findall(final))
  cells, where = {}, {}
  for name, cycle, kind, _, what in NODE.findall((work / 'mapping.dot').read_text()):
    cell, unit = name.split('.')[:2]
    c = cells.setdefault(cell, {'ops': [], 'consts': 0, 'routes': False})
    if kind == 'val':
      c['routes'] = True
    elif opcode[what] == 'const':
      c['consts'] += 1
    else:
      c['ops'].append([int(cycle), unit, opcode[what]])
      where[what] = [cell, int(cycle), unit, opcode[what]]
  for c in cells.values():
    c['ops'].sort()
  ops = sum(1 for c in cells.values() for _, _, o in c['ops'] if o not in NOT_OPS)
  pe = {k: v for k, v in cells.items() if k.startswith('pe_')}
  summary = dict(
      ops=ops,
      pes_computing=sum(1 for v in pe.values() if any(o not in NOT_OPS for _, _, o in v['ops'])),
      pes_routing_only=sum(1 for v in pe.values() if not v['ops']),
      mem_ports_used=sum(1 for k, v in cells.items() if k.startswith('mem') and v['ops']),
      io_pins_used=sum(1 for k, v in cells.items() if k.startswith('io_') and v['ops']))
  edges = sorted([a, b, operand] for a, b, operand in EDGE.findall(final) if a in where and b in where)
  return dict(cells=dict(sorted(cells.items())), summary=summary, ops=dict(sorted(where.items())), edges=edges)


def build():
  mapping = {(r['kernel'], r['arch_opts'], r['ii']): r for r in csv.DictReader(open(OUT / 'mapping.csv'))}
  res = {}
  for mf in sorted(GEN.glob('*/manifest.json')):
    man = json.loads(mf.read_text())
    res[man['arch']] = arch = {}
    for k in man['kernels']:
      p = placement(k['job'])
      row = mapping[(k['kernel'], man['arch_opts'], str(k['ii']))]
      assert p['summary']['ops'] == int(row['ops']), f"{k['job']}: {p['summary']['ops']} ops placed, mapping.csv has {row['ops']}"
      arch[k['kernel']] = dict(job=k['job'], ii=k['ii'], **p)
  return res


def render_md(res):
  md = ['# Kernel placement (Step 3)', '',
        'Machine-written by `cgra/placement.py` from CGRA-ME\'s `mapping.dot` and `final.dot` of every scheduled kernel '
        '(the listed Step 3 mappings of each array in `rtl/generated/`). A context is a cycle within the II; each '
        'function unit runs at most one op per context. Constants are counted, not listed.', '',
        '| Array | Kernel | II | Ops | PEs computing | PEs only routing or holding constants | Memory ports used | IO pins used |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
  for a, ks in res.items():
    for k, v in ks.items():
      s = v['summary']
      md.append(f"| {a} | `{k}` | {v['ii']} | {s['ops']} | {s['pes_computing']} | {s['pes_routing_only']} | "
                f"{s['mem_ports_used']} | {s['io_pins_used']} |")
  for a, ks in res.items():
    for k, v in ks.items():
      md += ['', f"## {a}: `{k}` (II {v['ii']})", '']
      for cell, c in v['cells'].items():
        ops = ', '.join(f'c{ctx} {unit} {op}' for ctx, unit, op in c['ops'])
        extra = [f"{c['consts']} const" if c['consts'] else '', 'routes' if c['routes'] and not c['ops'] else '']
        md.append(f"- `{cell}`: " + '; '.join(x for x in [ops, *extra] if x))
  md.append('')
  return '\n'.join(md)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--check', action='store_true', help='compare with the committed results; write nothing')
  args = ap.parse_args()
  res = build()
  js = json.dumps(res, indent=1) + '\n'
  md = render_md(res)
  if args.check:
    ok = all(p.is_file() and p.read_text() == t for p, t in ((OUT / 'placement.json', js), (OUT / 'placement.md', md)))
    print(f"placement.py --check: results/step3/placement.* {'match' if ok else 'differ from'} the mappings")
    return 0 if ok else 1
  (OUT / 'placement.json').write_text(js)
  (OUT / 'placement.md').write_text(md)
  n = sum(len(ks) for ks in res.values())
  print(f'wrote results/step3/placement.{{json,md}}: {n} kernels on {len(res)} arrays')
  return 0


if __name__ == '__main__':
  sys.exit(main())
