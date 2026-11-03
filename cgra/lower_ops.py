"""Lower custom-op markers in a CGRA-ME DFG to the specialized architecture's custom ops (Step 3).

Usage: python3 cgra/lower_ops.py IN.dot OUT.dot      (called by cgra/map.py for custom_ops kernels)

With -DGRU_CUSTOM_OPS (cgra/kernels/gru_kernel.h), TANH_FX, SIGMOID_FX, RSAT_FX and SAT16 compile to
a marker  v ^ MAGIC . Each marker xor becomes one op of cgra/ops/gen_ops.py:
  0x5A570000      -> act16(v, 0)   tanh
  0x5A570001      -> act16(v, 1)   sigmoid
  0x5A570100 + k  -> rsat16(v, k)  sat16(rnd(v >> k)), k = 0: sat16(v)
The data input becomes the LHS operand (the FU's a input) and a new constant k/mode the RHS (b), so
the mapper routes them to the right FU inputs. Prints the number of ops lowered of each kind.
"""
import re
import sys
from collections import Counter

MAGIC = {0x5A570000: ('act16', 0), 0x5A570001: ('act16', 1)}
MAGIC.update({0x5A570100 + k: ('rsat16', k) for k in range(32)})


def lower(text):
  node_re = re.compile(r'^(\s*)("?[^\s"]+"?|"[^"]+") \[(.*)\];\s*$')
  edge_re = re.compile(r'^(\s*)("?[^\s"]+"?|"[^"]+") -> ("?[^\s"]+"?|"[^"]+") \[(.*)\];\s*$')
  lines = text.splitlines()
  nodes, edges = {}, []
  for i, line in enumerate(lines):
    m = edge_re.match(line)
    if m:
      edges.append([i, m.group(2), m.group(3), m.group(4)])
      continue
    m = node_re.match(line)
    if m:
      nodes[m.group(2)] = (i, m.group(3))
  opcode = {n: re.search(r'opcode=(\w+)', a).group(1) for n, (_, a) in nodes.items() if 'opcode=' in a}
  value = {n: int(re.search(r'constVal="?(-?\d+)"?', a).group(1)) for n, (_, a) in nodes.items()
           if opcode.get(n) == 'const' and 'constVal' in a}
  inputs = {}
  for e in edges:
    inputs.setdefault(e[2], []).append(e)
  counts = Counter()
  new_nodes, drop_edges = [], set()
  for n, op in opcode.items():
    if op != 'xor' or len(inputs.get(n, [])) != 2:
      continue
    magic = [e for e in inputs[n] if value.get(e[1]) in MAGIC]
    if len(magic) != 1:
      continue
    kind, k = MAGIC[value[magic[0][1]]]
    data = [e for e in inputs[n] if e is not magic[0]][0]
    i, attrs = nodes[n]
    lines[i] = lines[i].replace('opcode=xor', f'opcode={kind}')
    data_line = lines[data[0]]
    lines[data[0]] = re.sub(r'operand=\w+', 'operand=LHS', data_line)
    drop_edges.add(magic[0][0])
    cname = f'"{n.strip(chr(34))}_k"'
    new_nodes.append(f'    {cname} [opcode=const, constVal="{k}"];')
    new_nodes.append(f'    {cname} -> {n} [operand=RHS];')
    counts[f'{kind}({k})' if kind == 'act16' else kind] += 1
  # drop the marker edges; drop magic constants that are now unused
  used = Counter(e[1] for e in edges if e[0] not in drop_edges)
  out = []
  for i, line in enumerate(lines):
    if i in drop_edges:
      continue
    m = node_re.match(line)
    if m and not edge_re.match(line) and value.get(m.group(2)) in MAGIC and used[m.group(2)] == 0:
      continue
    out.append(line)
  close = max(i for i, l in enumerate(out) if l.strip() == '}')
  out[close:close] = new_nodes
  return '\n'.join(out) + '\n', counts


def main():
  src, dst = sys.argv[1], sys.argv[2]
  text, counts = lower(open(src).read())
  open(dst, 'w').write(text)
  print(' '.join(f'{k}={v}' for k, v in sorted(counts.items())) or 'no markers')
  return 0


if __name__ == '__main__':
  sys.exit(main())
