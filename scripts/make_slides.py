"""Write docs/slides.html: a short slide deck that walks a team through each step of the project.

Usage (repo root): python3 scripts/make_slides.py [--check]
Every number on the slides is read from the committed results/ files (and rtl/generated/<arch>/
manifest.json); each slide's footer names its sources. --check exits 1 if docs/slides.html is not
what the current results produce.

The page is self-contained (no network): open it in a browser. Keys: right / left arrow, space,
Page Up / Down, Home / End; T toggles light / dark; printing gives one slide per page.
"""
import argparse
import csv
import html
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RES = REPO / 'results'
OUT = REPO / 'docs' / 'slides.html'
ARCHS = ['hycube4', 'hycube8', 'gru4']  # generic first, then specialized
NAME = {'hycube4': 'HyCUBE 4×4', 'hycube8': 'HyCUBE 8×8', 'gru4': 'gru 4×4'}


def js(path):
  return json.loads((RES / path).read_text())


def n(v):
  return f'{int(round(float(v))):,}'


def e(s):
  return html.escape(str(s), quote=True)


def load():
  d = {}
  d['cyc'] = {r['arch']: r for r in csv.DictReader(open(RES / 'step5' / 'cycles.csv'))}
  d['syn'] = js('step5/synth.json')['arrays']
  d['man'] = {a: json.loads((REPO / 'rtl' / 'generated' / a / 'manifest.json').read_text()) for a in ARCHS}
  d['num'] = js('step1/numerics.json')
  d['acc'] = js('step2/accuracy.json')
  d['base'] = js('step2/baseline.json')['rows']
  d['vs'] = js('step2/vector_set.json')
  train = (RES / 'step2' / 'train_curve.md').read_text()
  get = lambda label: re.search(rf'\| {re.escape(label)}[^|]* \| ([0-9.]+) \|', train).group(1)  # noqa: E731
  d['train'] = dict(episodes=get('Training episodes'), ckpt=get('Checkpoint env step'),
                    first=get('Mean return, first 10 episodes'), last=get('Mean return, last 10 episodes'))
  d['smoke0'] = js('step0/cgrame_smoke.json')
  env = (RES / 'step0' / 'env.txt').read_text()
  ver = lambda pat: re.search(pat, env).group(1)  # noqa: E731
  d['ver'] = dict(clang=ver(r'clang version ([\d.]+)'), verilator=ver(r'Verilator ([\d.]+)'),
                  yosys=ver(r'Yosys ([\d.]+)'), cocotb=ver(r'cocotb\s+([\d.]+)'), gurobi=ver(r'libgurobi\.so\.([\d.]+)'))
  d['nat'] = js('step3/native_check.json')
  d['map'] = list(csv.DictReader(open(RES / 'step3' / 'mapping.csv')))
  d['shared'] = js('step4/shared_array.json')
  d['lint'] = js('step4/lint.json')
  d['smoke4'] = js('step4/smoke.json')
  d['prot'] = js('step4/protocol.json')
  d['reg'] = js('step5/regression.json')['summary']
  d['reg8'] = {a: js(f'step5/regression_8blocks_{a}.json')['summary'][a] for a in ARCHS}
  d['rep'] = js('step6/reproduce_fast.json')
  d['range'] = js('step2/range_summary.json')
  d['place'] = js('step3/placement.json')
  d['attempts'] = list(csv.DictReader(open(RES / 'step3' / 'attempts.csv')))
  return d


def foot(*sources):
  return ' · '.join(f'<code>{e(s)}</code>' for s in sources)


def slide(kicker, title, body, sources=(), cls=''):
  src = f'<span>Sources: {foot(*sources)}</span>' if sources else '<span></span>'
  return (f'<section class="slide {cls}" aria-label="{e(title)}">\n<div class="kicker">{kicker}</div>\n'
          f'<h1>{title}</h1>\n{body}\n<div class="foot">{src}<span class="pageno"></span></div>\n</section>')


def tile(label, value, note=''):
  return (f'<div class="tile"><div class="label">{label}</div><div class="value">{value}</div>'
          + (f'<div class="note">{note}</div>' if note else '') + '</div>')


def schedule_text(man):
  """'gru_mac1 ×3 (II 1) · ...' in schedule order."""
  ii = {k['kernel']: k['ii'] for k in man['kernels']}
  order, count = [], {}
  for r in man['runs']:
    if r['kernel'] not in count:
      order.append(r['kernel'])
    count[r['kernel']] = count.get(r['kernel'], 0) + 1
  return ' · '.join(f'<span class="k"><code>{k}</code>{" ×" + str(count[k]) if count[k] > 1 else ""} '
                    f'<span class="muted">II {ii[k]}</span></span>' for k in order)


def short(k):
  """Kernel name without the gru_ prefix and the custom-op _x suffix."""
  k = k[4:] if k.startswith('gru_') else k
  return k[:-2] if k.endswith('_x') else k


def arch_facts(d, a):
  man, syn, cyc = d['man'][a], d['syn'][a], d['cyc'][a]
  opts = {k: int(v) for k, v in re.findall(r'(\w+)=(\d+)', man['arch_opts'])}
  return dict(pes=opts['rows'] * opts['cols'], mem=len(man['memory_ports']), io=len(man['io_pins']),
              contexts=man['contexts'], runs=len(man['runs']), loads=int(cyc['config_loads']), chain=man['cfg_bits'],
              rom_bits=syn['config_rom']['bits'])


def timeline(d, a):
  """One block step in time order: (kind, kernel, cycles), kind = load | run | over; adds up to the RTL's count."""
  man = d['man'][a]
  ii = {k['kernel']: k['ii'] for k in man['kernels']}
  kc = {r['kernel']: r['kernel_cycles'] for r in d['shared']['rows'] if r['arch'] == a}
  seq, loaded = [], None
  for r in man['runs']:
    k = r['kernel']
    if k != loaded:  # the controller loads a configuration only when the kernel changes
      seq.append(('load', k, man['cfg_bits']))
      loaded = k
    seq.append(('run', k, kc[k]))
    seq.append(('over', k, ii[k] + r['tail'] + 1))  # II + drain tail + 1 stop cycle
  c = d['cyc'][a]
  tot = lambda kind: sum(v for t, _, v in seq if t == kind)  # noqa: E731
  assert (tot('load'), tot('run'), tot('over')) == (int(c['config_cycles']), int(c['kernel_cycles_tb']),
                                                     int(c['run_overhead'])), f'{a}: timeline does not match cycles.csv'
  assert sum(v for _, _, v in seq) == int(c['rtl_start_to_done'])
  return seq


SEG = {'load': ('s1', 'Configuration load'), 'run': ('s2', 'Kernel run'), 'over': ('s3', 'Controller overhead')}


def timeline_svg(m):
  """One block step per array, to scale, in time order."""
  W, left, right, top, row_h, bar_h = 1136, 104, 74, 6, 50, 20
  plot_w, xmax = W - left - right, 70000
  H = top + row_h * len(ARCHS) + 18
  out = [f'<svg class="chart" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         'aria-label="One block step per array in time order: configuration loads, kernel runs and controller overhead">']
  for t in range(0, xmax + 1, 10000):
    x = left + plot_w * t / xmax
    out.append(f'<line class="grid" x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + row_h * len(ARCHS) - 8}"/>')
    out.append(f'<text class="tick" x="{x:.1f}" y="{top + row_h * len(ARCHS) + 8}" text-anchor="middle">'
               f'{"0" if t == 0 else f"{t // 1000}K"}</text>')
  for i, a in enumerate(ARCHS):
    y = top + i * row_h + 4
    out.append(f'<text class="rowlabel" x="{left - 12}" y="{y + bar_h / 2 + 5:.1f}" text-anchor="end">{NAME[a]}</text>')
    x = left
    for kind, k, v in m['timeline'][a]:
      w = plot_w * v / xmax
      cls, what = SEG[kind]
      tip = e(f'{NAME[a]} · {what}, {short(k)}: {v:,} cycles')
      out.append(f'<rect class="seg {cls}" x="{x:.2f}" y="{y}" width="{max(w, 0.6):.2f}" height="{bar_h}"/>')
      hx, hw = (x + w / 2 - 4, 8) if w < 8 else (x, w)
      out.append(f'<rect class="hit" x="{hx:.2f}" y="{y - 3}" width="{hw:.2f}" height="{bar_h + 6}" tabindex="0" '
                 f'data-tip="{tip}"><title>{tip}</title></rect>')
      if kind == 'load':
        out.append(f'<text class="seglabel" x="{x + 2:.1f}" y="{y + bar_h + 13}">{short(k)}</text>')
      x += w
    out.append(f'<text class="total" x="{x + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}">{int(m["cyc"][a]["rtl_start_to_done"]):,}</text>')
  out.append('</svg>')
  legend = ''.join(f'<span class="key"><i class="sw {cls}"></i>{what}</span>' for cls, what in SEG.values())
  return (f'<div class="legend">{legend}<span class="muted">· labels: the kernel each load brings in · '
          f'axis: cycles from start to done</span></div>{"".join(out)}')


# Dataflow of one block step (dyngru): nodes (id, x, y, w, h, main, detail, HyCUBE kernels, gru kernels) and edges.
DF_NODES = [
    ('x', 0, 74, 92, 44, 'x<sub>k</sub>', '64 values', None, None),
    ('W', 0, 164, 92, 44, 'W<sub>k</sub>', '64 × 192', None, None),
    ('h', 0, 338, 92, 44, 'h<sub>k</sub>', 'old state', None, None),
    ('b', 339, 0, 100, 34, 'b<sub>k</sub>', '', None, None),
    ('mac', 128, 63, 150, 246, 'x<sub>k</sub> · W<sub>k</sub>', 'multiply-accumulate: each of the 192 sums needs all 64 inputs',
     'mac1 ×3', 'mac'),
    ('pre', 314, 63, 150, 246, '+ b, round', 'g in Q4.11, for the r, c and u gates', 'pre ×3', 'gate_r, gate_h'),
    ('sr', 496, 63, 146, 66, 'r = σ(g<sub>r</sub>)', '', 'act, rc', 'gate_r'),
    ('su', 496, 243, 146, 66, 'u = σ(g<sub>u</sub> − 1)', '', 'act, blend', 'gate_h'),
    ('rc', 676, 153, 130, 66, 'r ⊙ g<sub>c</sub>', '', 'rc', 'gate_r'),
    ('th', 840, 153, 130, 66, 'c = tanh(·)', '', 'act', 'gate_h'),
    ('bl', 1004, 243, 132, 150, 'h′ = h + u ⊙ (c − h)', 'one multiply', 'blend', 'gate_h'),
]
DF_EDGES = [
    [(92, 96), (128, 96)], [(92, 186), (128, 186)],
    [(278, 96), (314, 96)], [(278, 186), (314, 186)], [(278, 276), (314, 276)], [(389, 34), (389, 63)],
    [(464, 96), (496, 96)], [(464, 186), (676, 186)], [(464, 276), (496, 276)],
    [(642, 96), (741, 96), (741, 153)], [(806, 186), (840, 186)], [(970, 186), (1070, 186), (1070, 243)],
    [(642, 276), (1004, 276)], [(92, 360), (1004, 360)], [(1070, 393), (1070, 412), (46, 412), (46, 382)],
]
DF_LABELS = [
    ('g<sub>r</sub>', 480, 92), ('g<sub>c</sub>', 570, 182), ('g<sub>u</sub>', 480, 272), ('r', 692, 92), ('c', 1020, 182),
    ('u', 823, 272), ('h<sub>k</sub>: the blend also reads the old state', 548, 356),
    ('next step: h′ stays in the scratchpad as h<sub>k</sub>; the host also reads it to build the next x<sub>k</sub>', 558, 408),
]


def dataflow_html():
  W, H = 1136, 418
  edges = ''.join(f'<polyline class="edge" points="{" ".join(f"{x},{y}" for x, y in pts)}" marker-end="url(#ah)"/>'
                  for pts in DF_EDGES)
  svg = (f'<svg class="dfedges" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true"><defs>'
         '<marker id="ah" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
         f'<path class="ahead" d="M0,0 L8,4 L0,8 z"/></marker></defs>{edges}</svg>')
  nodes = []
  for _, x, y, w, h, main, detail, hy, gr in DF_NODES:
    kind = 'in' if hy is None else 'op'
    tags = (f'<div class="tags"><span>HyCUBE</span> {hy}<br><span>gru</span> {gr}</div>' if hy else '')
    det = f'<div class="det">{detail}</div>' if detail else ''
    nodes.append(f'<div class="dfnode {kind}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                 f'<div class="main">{main}</div>{det}{tags}</div>')
  labels = ''.join(f'<div class="dflabel" style="left:{x}px;top:{y}px">{t}</div>' for t, x, y in DF_LABELS)
  return (f'<div class="dfg" style="width:{W}px;height:{H}px" role="img" aria-label="Dataflow of one GRU block step">'
          f'{svg}{"".join(nodes)}{labels}</div>')


def array_grid(kind):
  side = 'mem' if kind == 'gru' else 'io'
  rows = [['corner'] + ['io'] * 4 + ['corner']]
  for _ in range(4):
    rows.append(['mem'] + (['mac', 'pe', 'pe', 'act'] if kind == 'gru' else ['pe'] * 4) + [side])
  rows.append(rows[0])
  text = {'io': 'IO', 'mem': 'mem', 'pe': 'PE', 'mac': 'MAC', 'act': 'ACT', 'corner': ''}
  cells = ''.join(f'<div class="cell {c}{" side" if j in (0, 5) else ""}">{text[c]}</div>'
                  for row in rows for j, c in enumerate(row))
  return f'<div class="agrid">{cells}</div>'


SYM = {'mul': '×', 'add': '+', 'sub': '−', 'shl': '<<', 'ashr': '>>', 'lshr': '>>', 'and': '&', 'or': '|', 'xor': '^',
       'load': 'ld', 'store': 'st', 'act16': 'act', 'rsat16': 'rsat', 'icmp': 'cmp', 'input': 'in', 'output': 'out'}


def place_grid(v, kind, detailed, cell=68, side=34, edge=16, gap=4, rings=None):
  """A kernel's placement on a 4x4 array: per cell, the ops of each context (detailed) or all of them."""
  cells, ii = v['cells'], v['ii']

  def content(cid):
    c = cells.get(cid)
    if not c or (not c['ops'] and not c['routes']):
      return '', 'idle'
    if not c['ops']:
      return '<div class="rt">route</div>', ''
    if not detailed:
      seen = []
      for _, unit, op in c['ops']:
        if SYM[op] not in seen:
          seen.append(SYM[op])
      return ' '.join(seen), ''
    lines = []
    for ctx in range(ii):
      ops = [f'<u>{SYM[o]}</u>' if unit == 'MUL' else SYM[o] for cx, unit, o in c['ops'] if cx == ctx]
      if ops:
        lines.append(f'<div><i>{ctx}</i>{" ".join(ops)}</div>')
    return ''.join(lines), ''

  layout = [['corner'] + [f'io_top_{c}' for c in range(4)] + ['corner']]
  for r in range(4):
    right = f'mem_right_{r}' if kind == 'gru' else f'io_right_{r}'
    layout.append([f'mem_{r}'] + [f'pe_c{c}_r{r}' for c in range(4)] + [right])
  layout.append(['corner'] + [f'io_bottom_{c}' for c in range(4)] + ['corner'])
  out = []
  for row in layout:
    for cid in row:
      if cid == 'corner':
        out.append('<div class="pcell corner"></div>')
        continue
      text, state = content(cid)
      typ = 'pe' if cid.startswith('pe_') else 'mem' if cid.startswith('mem') else 'io'
      if typ == 'pe' and kind == 'gru':
        col = int(cid.split('_')[1][1:])
        typ += ' mac' if col == 0 else ' act' if col == 3 else ''
      tip = e(f"{cid}: " + (', '.join(f'context {cx} {u} {o}' for cx, u, o in cells[cid]['ops']) if cid in cells and cells[cid]['ops']
                            else 'routes values' if cid in cells and cells[cid]['routes'] else 'unused'))
      ring = ''
      if rings and cid in rings:
        shadows = ', '.join(f'inset 0 0 0 {3 * (i + 1)}px var(--{s})' for i, s in enumerate(rings[cid]))
        ring = f' style="box-shadow:{shadows}"'
      out.append(f'<div class="pcell {typ} {state}" title="{tip}"{ring}>{text}</div>')
  style = (f'grid-template-columns:{side}px repeat(4, {cell}px) {side}px;'
           f'grid-template-rows:{edge}px repeat(4, {cell}px) {edge}px;gap:{gap}px')
  return f'<div class="pgrid{" compact" if not detailed else ""}" style="{style}">{"".join(out)}</div>'


def place_panel(name, v, kind, detailed, **kw):
  s = v['summary']
  head = (f'<div class="phead"><code>{short(name)}</code> <span class="muted">II {v["ii"]} · {s["ops"]} ops'
          + (f' · {s["pes_computing"]} PEs compute' if detailed else '') + '</span></div>')
  return f'<div class="ppanel">{head}{place_grid(v, kind, detailed, **kw)}</div>'


def mac_paths(v):
  """The data path of one gru_mac iteration, per gate: x load (shared) and W load -> multiply -> running-sum add
  -> store, from placement.json's ops and edges (address arithmetic left out)."""
  ops, preds = v['ops'], {}
  for a, b, operand in v['edges']:
    preds.setdefault(b, []).append((a, operand))
  chains = []
  for st in (o for o, (_, _, _, opc) in ops.items() if opc == 'store'):
    add = next(a for a, operand in preds[st] if operand == 'data')
    mul = next(a for a, _ in preds[add] if a != add and ops[a][3] == 'mul')
    assert ops[add][3] == 'add' and (add, 'any2input') in preds[add], f'{add}: not a running sum'
    chains.append(dict(store=st, add=add, mul=mul, loads=[a for a, _ in preds[mul] if ops[a][3] == 'load']))
  shared = set.intersection(*(set(c['loads']) for c in chains))
  assert len(chains) == 3 and len(shared) == 1, 'expected three gates sharing one x load'
  x = shared.pop()
  for c in chains:
    c['w'] = next(a for a in c['loads'] if a != x)
  # LLVM numbers values in program order: gru_mac.c updates sr, sc, su in that order.
  num = lambda name: int(re.search(r'\d+', name).group())  # noqa: E731
  chains.sort(key=lambda c: num(c['mul']))
  for key in ('w', 'add', 'store'):
    assert [num(c[key]) for c in chains] == sorted(num(c[key]) for c in chains), f'gate order differs by {key}'
  for g, c in zip('rcu', chains):
    c['gate'] = g
  return x, chains


def cell_name(cid):
  m = re.match(r'pe_c(\d)_r(\d)', cid)
  if m:
    return f'PE c{m.group(1)} r{m.group(2)}'
  m = re.match(r'mem(_right)?_(\d)', cid)
  return f"{'right' if m.group(1) else 'left'} memory port, row {m.group(2)}"


def trace_slide(m):
  v = m['place']['gru4']['gru_mac']
  ops = v['ops']
  x, chains = mac_paths(v)
  cell, side, edge, gap = 78, 40, 14, 6
  widths, heights = [side] + [cell] * 4 + [side], [edge] + [cell] * 4 + [edge]
  xs = [sum(widths[:j]) + gap * j for j in range(6)]
  ys = [sum(heights[:i]) + gap * i for i in range(6)]
  W, H = xs[-1] + side, ys[-1] + edge

  def center(cid):
    mm = re.match(r'pe_c(\d)_r(\d)', cid)
    if mm:
      j, i = int(mm.group(1)) + 1, int(mm.group(2)) + 1
    else:
      mm = re.match(r'mem(_right)?_(\d)', cid)
      j, i = (5 if mm.group(1) else 0), int(mm.group(2)) + 1
    return xs[j] + widths[j] / 2, ys[i] + heights[i] / 2, (12 if j in (0, 5) else 30)

  cls = {'r': 's1', 'c': 's2', 'u': 's3'}
  arrows, rings = [], {}
  for gi, c in enumerate(chains):
    s = cls[c['gate']]
    for op in (x, c['w'], c['mul'], c['store']):
      rings.setdefault(ops[op][0], [])
      if s not in rings[ops[op][0]]:
        rings[ops[op][0]].append(s)
    for a, b in ((x, c['mul']), (c['w'], c['mul']), (c['add'], c['store'])):
      (x1, y1, r1), (x2, y2, r2) = center(ops[a][0]), center(ops[b][0])
      dx, dy = x2 - x1, y2 - y1
      L = (dx * dx + dy * dy) ** 0.5
      ux, uy, off = dx / L, dy / L, (gi - 1) * 7
      sx, sy = x1 + ux * r1 - uy * off, y1 + uy * r1 + ux * off
      ex, ey = x2 - ux * (r2 + 2) - uy * off, y2 - uy * (r2 + 2) + ux * off
      arrows.append(f'<line class="trace {s}" x1="{sx:.1f}" y1="{sy:.1f}" x2="{ex:.1f}" y2="{ey:.1f}" marker-end="url(#ah-{s})"/>')
  markers = ''.join(f'<marker id="ah-{s}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">'
                    f'<path class="tr-{s}" d="M0,0 L8,4 L0,8 z"/></marker>' for s in ('s1', 's2', 's3'))
  svg = (f'<svg class="traceov" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true"><defs>{markers}</defs>'
         f'{"".join(arrows)}</svg>')
  grid = place_grid(v, 'gru', True, cell=cell, side=side, edge=edge, gap=gap, rings=rings)
  xc = ops[x]
  steps = [f'<li><b>x</b> is loaded once, on the {cell_name(xc[0])} (context {xc[1]}), and goes to all three gates\' multiplies.</li>']
  for c in chains:
    w, mu, ad, st = (ops[c[k]] for k in ('w', 'mul', 'add', 'store'))
    same = 'the same PE' if ad[0] == mu[0] else cell_name(ad[0])
    steps.append(f'<li><span class="key"><i class="sw {cls[c["gate"]]}"></i><b>{c["gate"]} gate</b></span>: W from the {cell_name(w[0])} '
                 f'→ × on {cell_name(mu[0])} (context {mu[1]}) → + into the running sum S<sub>{c["gate"]}</sub> on {same} '
                 f'(context {ad[1]}) → stored on the {cell_name(st[0])} (context {st[1]}).</li>')
  mul_cols = sorted({int(ops[c['mul']][0][4]) for c in chains})
  mac_note = ('none of them in the left MAC column' if 0 not in mul_cols
              else f"{sum(int(ops[c['mul']][0][4]) == 0 for c in chains)} in the MAC column")
  body = f'''
<div class="tracewrap">
<div><div class="tracegrid" style="width:{W}px;height:{H}px">{grid}{svg}</div>
<p class="caption2 small" style="max-width:{W}px">PE c<i>X</i> r<i>Y</i>: column <i>X</i> from the left (0 is the MAC column, 3 the ACT column), row <i>Y</i> from the top. Rings: the cells on each gate's path.</p></div>
<div>
<ol class="steps-ol">{''.join(steps)}</ol>
<ul class="tiny">
<li>The data enters from both edges and meets in the middle: the three multiplies run in columns {', '.join(map(str, mul_cols))} ({mac_note}), and one sum travels back across the array to be stored.</li>
<li>Each × and its + share a PE: the sum stays in that PE's register from one iteration to the next (the loop-carried running sum).</li>
<li>A new iteration starts every II = {v['ii']} cycles and the contexts repeat with it, so a + in context 0 after a × in context 1 runs one cycle later, in the next round; meanwhile the next iteration's loads are already under way. Address arithmetic (the remaining adds, shifts and one multiply) runs on the other PEs and is not drawn.</li>
</ul>
</div>
</div>'''
  return slide('Step 3 · Placement', 'Following one <code>gru_mac</code> iteration across <code>gru</code> 4×4', body,
               ['results/step3/placement.json', 'cgra/kernels/gru_mac/gru_mac.c'])


def compare_rows(m):
  """Rows of the gru 4x4 vs HyCUBE 4x4 / 8x8 comparison: ('section', title) or
  (label, [text per array], index of the best value or None, 'lower' | 'higher' | None)."""
  F, cyc, host, area, path = m['facts'], m['cyc'], m['host'], m['area'], m['path']
  ref = 'hycube4'
  spec = [
      ('Array', None),
      ('Processing elements (PEs)', [F[a]['pes'] for a in ARCHS], '{:,}', None),
      ('Memory ports', [F[a]['mem'] for a in ARCHS], '{:,}', None),
      ('Contexts (the largest II)', [F[a]['contexts'] for a in ARCHS], '{:,}', None),
      ('One block step (cycles)', None),
      ('Kernel runs', [F[a]['runs'] for a in ARCHS], '{:,}', 'lower'),
      ('Configuration loads × chain bits', [int(cyc[a]['config_cycles']) for a in ARCHS],
       [f"{F[a]['loads']} × {F[a]['chain']:,} = {int(cyc[a]['config_cycles']):,}" for a in ARCHS], 'lower'),
      ('Kernel runs, cycles', [int(cyc[a]['kernel_cycles_tb']) for a in ARCHS], '{:,}', 'lower'),
      ('Controller overhead', [int(cyc[a]['run_overhead']) for a in ARCHS], '{:,}', 'lower'),
      ('Start to done', [int(cyc[a]['rtl_start_to_done']) for a in ARCHS], '{:,}', 'lower'),
      ('With host transfers (x in, h out)', [host[a] for a in ARCHS], '{:,}', 'lower'),
      ('Speed vs HyCUBE 4×4', [host[ref] / host[a] for a in ARCHS], '{:.2f}×', 'higher'),
      ('Hardware (Nangate45 cells; memories not included)', None),
      ('Logic area, µm² (array + controller)', [area[a] for a in ARCHS], '{:,.0f}', 'lower'),
      ('Slowest module path, ps (clock bound)', [path[a] for a in ARCHS],
       [f'{path[a]:.0f} (≤ {1e6 / path[a]:.0f} MHz)' for a in ARCHS], 'lower'),
      ('Block step at that clock, µs (at least)', [m['bound'][a] for a in ARCHS], '{:.1f}', 'lower'),
      ('Area × cycles vs HyCUBE 4×4', [area[a] * host[a] / (area[ref] * host[ref]) for a in ARCHS], '{:.2f}', 'lower'),
      ('Area × time vs HyCUBE 4×4', [area[a] * host[a] * path[a] / (area[ref] * host[ref] * path[ref]) for a in ARCHS],
       '{:.2f}', 'lower'),
  ]
  rows = []
  for r in spec:
    if r[1] is None:
      rows.append(('section', r[0]))
      continue
    label, vals, fmt, better = r
    texts = fmt if isinstance(fmt, list) else [fmt.format(v) for v in vals]
    best = None if better is None else (min if better == 'lower' else max)(range(len(vals)), key=lambda i: vals[i])
    rows.append((label, texts, best, better))
  return rows


def compare_table(m):
  body = []
  for r in compare_rows(m):
    if r[0] == 'section':
      body.append(f'<tr class="section"><td colspan="5">{r[1]}</td></tr>')
      continue
    label, texts, best, better = r
    cells = ''.join(f'<td class="num">{"<b>" + t + "</b>" if i == best else t}</td>' for i, t in enumerate(texts))
    arrow = {'lower': 'lower ↓', 'higher': 'higher ↑', None: ''}[better]
    body.append(f'<tr><td>{label}</td>{cells}<td class="better">{arrow}</td></tr>')
  head = ''.join(f'<th class="num">{NAME[a]}</th>' for a in ARCHS)
  return (f'<table class="data cmp"><thead><tr><th></th>{head}<th>Better</th></tr></thead>'
          f'<tbody>{"".join(body)}</tbody></table>')


def metrics(d):
  """The derived numbers the slides and docs/WRITEUP_CONCISE.md quote (same formulas as eval/plots.py)."""
  cyc, syn, man = d['cyc'], d['syn'], d['man']
  m = dict(cyc=cyc, syn=syn, man=man)
  m['host'] = host = {a: int(cyc[a]['rtl_with_host']) for a in ARCHS}
  m['area'] = area = {a: syn[a]['total_area_um2'] for a in ARCHS}
  m['path'] = path = {a: syn[a]['array']['max_delay_ps'] for a in ARCHS}
  m['speed'] = host['hycube4'] / host['gru4']
  m['axc'] = axc = area['gru4'] * host['gru4'] / (area['hycube4'] * host['hycube4'])
  m['axt'] = axc * path['gru4'] / path['hycube4']
  m['h8'] = host['hycube4'] / host['hycube8']
  m['bound'] = {a: host[a] * path[a] * 1e-6 for a in ARCHS}
  m['share'] = {a: 100 * float(cyc[a]['config_share']) for a in ARCHS}
  m['agree'] = [100 * (float(cyc[a]['rtl_over_model']) - 1) for a in ARCHS]
  m['base'] = {(r['platform'], r['kernel'], r['batch']): r['median_us'] for r in d['base']}
  m['acc'], m['tg'] = d['acc']['real'], d['acc']['targets']
  m['num'] = d['num']
  m['reg8'] = reg8 = d['reg8']
  words = {reg8[a]['checked'] for a in ARCHS}
  assert len(words) == 1 and all(reg8[a]['mismatches'] == 0 and reg8[a]['passed'] for a in ARCHS)
  m['words'] = words.pop()
  m['vs'] = d['vs']['sets']
  m['nat'] = d['nat']['totals']
  m['smoke_runs'] = d['smoke0']['runs']
  m['smoke_ok'] = all(r['verilator_dc0']['pass'] and r['verilator_dc1']['pass'] for r in m['smoke_runs'])
  m['prot_checks'] = len(d['prot']['rows'][0]['checks'])
  m['gru_maps'] = [r for r in d['map'] if r['kernel'].startswith('gru_') and r['status'] == 'mapped']
  m['v'] = d['ver']
  m['facts'] = {a: arch_facts(d, a) for a in ARCHS}
  m['timeline'] = {a: timeline(d, a) for a in ARCHS}
  m['rng'] = d['range']['real']
  m['place'] = d['place']
  return m


def slides(d):
  m = metrics(d)
  (cyc, syn, man, host, area, path, speed, axc, axt, h8, bound, share, agree, base, acc, tg, num, reg8, words, vs, nat,
   smoke_runs, smoke_ok, prot_checks, gru_maps, v, F, rng) = (
      m[k] for k in ('cyc', 'syn', 'man', 'host', 'area', 'path', 'speed', 'axc', 'axt', 'h8', 'bound', 'share', 'agree',
                     'base', 'acc', 'tg', 'num', 'reg8', 'words', 'vs', 'nat', 'smoke_runs', 'smoke_ok', 'prot_checks',
                     'gru_maps', 'v', 'facts', 'rng'))
  reg = d['reg']
  S = []

  # title
  S.append(f'''<section class="slide title" aria-label="Title">
<div class="kicker">EECS 573 · world-model-cgra</div>
<h1 class="big">Accelerating DreamerV3's recurrent world-model step on CGRAs</h1>
<p class="sub">A generic CGRA (CGRA-ME's HyCUBE) against one specialized for the workload (<code>gru</code>), from the trained model down to bit-exact RTL.</p>
<div class="tiles three">
{tile('Bit-exact RTL on 3 arrays', f'{words:,}', 'h words per array, all 8 blocks, 0 mismatches')}
{tile('Specialized vs generic 4×4', f'{speed:.2f}× fewer', 'cycles per block step, with host transfers')}
{tile('Where the generic cycles go', f'{share["hycube4"]:.0f}%', 'of a HyCUBE 4×4 block step is configuration loading')}
</div>
<div class="foot"><span>Sources: {foot('results/step5/regression_8blocks_<arch>.json', 'results/step5/cycles.csv', 'results/step5/synth.json')}</span><span class="pageno"></span></div>
</section>''')

  # the workload: where the kernel sits in one sequence-model step
  S.append(slide('The workload', 'One GRU block step of the RSSM sequence model', '''
<div class="cols">
<ul>
<li>DreamerV3's world model runs this step for every observed and every imagined time step (15-step imagination rollouts train the actor and critic).</li>
<li>The state h is split into <b>8 blocks of 64</b>. Within a step, block k's GRU reads only its own x<sub>k</sub>, h<sub>k</sub> and weights W<sub>k</sub>: the 8 blocks are independent.</li>
<li>Between steps, the host layers mix all 8 blocks to build the next inputs, so they stay off the CGRA.</li>
<li>On the CGRA, W<sub>k</sub> and h<sub>k</sub> stay in the scratchpad; per step the host writes x<sub>k</sub> (64 words) and reads h<sub>k</sub> (64 words).</li>
</ul>
<div class="flowv">
<div class="box">h<sub>t−1</sub> (8 blocks × 64), the stochastic state z<sub>t−1</sub>, the action a<sub>t−1</sub></div><div class="down">↓</div>
<div class="box">Host layers (<code>dynin</code>, <code>dynhid</code>): mix all 8 blocks, then one x<sub>k</sub> per block <span class="muted">— CPU</span></div><div class="down">↓ x<sub>k</sub>, 64 words in</div>
<div class="box strong"><b><code>dyngru</code> block step</b>, once per block: g = x<sub>k</sub>·W<sub>k</sub> + b<sub>k</sub> → r, c, u → new h<sub>k</sub> <span class="muted">— this project, on the CGRA</span></div><div class="down">↓ h<sub>k</sub>, 64 words out</div>
<div class="box">h<sub>t</sub> → z<sub>t</sub> is sampled from it, the actor picks a<sub>t</sub>, and the next step starts</div>
</div>
</div>''', ['docs/RSSM_team_plan.md §2–3']))

  # plan
  steps = [('0', 'Toolchain', 'containers, CGRA-ME smoke test'), ('1', 'Golden model', 'bit-accurate fixed point'),
           ('2', 'Workload', 'trained agent, test vectors'), ('3', 'Kernels + mapping', 'C for CGRA-ME, custom array'),
           ('4', 'RTL', 'gru_block around the array'), ('5', 'Evaluation', 'regression, cycles, synthesis'),
           ('6', 'Reproduction', 'write-up, one command')]
  cards = ''.join(f'<div class="step"><div class="num">{s}</div><div class="t">{t}</div><div class="d">{dd}</div></div>'
                  for s, t, dd in steps)
  S.append(slide('How we built it', 'Six steps, each a reviewed PR with its own check', f'''
<div class="steps">{cards}</div>
<ul class="spaced">
<li>Each step ends with <code>make verify-stepN</code>, which passes from a fresh clone with no training and no network.</li>
<li>Every number in the write-up cites a machine-written file under <code>results/</code>; a script checks it.</li>
<li><code>make reproduce-fast</code> re-runs every check: {d['rep']['total_wall_s']:,} s on one 16-core node.</li>
</ul>''', ['results/step6/reproduce_fast.json']))

  # step 0
  S.append(slide('Step 0 · Toolchain', 'One container, and an end-to-end proof', f'''
<div class="cols">
<ul>
<li><b>Hardware image</b> (Docker, or Singularity on clusters): CGRA-ME 2.0.1 with our patch, clang {v['clang']}, Verilator {v['verilator']}, Yosys {v['yosys']}, Icarus, cocotb {v['cocotb']}, Gurobi {v['gurobi']}.</li>
<li><b>Smoke test:</b> a MAC loop goes C → DFG → mapping → Verilog → bitstream → simulation. {'All' if smoke_ok else 'Not all'} {len(smoke_runs)} mappings (2 mappers × II 1, 2) are exact over {d['smoke0']['iterations_checked']} iterations.</li>
</ul>
<div>
<div class="subhead">What we learned about CGRA-ME</div>
<ul class="small">
<li>Its arithmetic shift right was a logical shift: patched.</li>
<li>Only innermost single-block loops map; no select, no signed compare.</li>
<li>No trip count, and the pipeline fill reads address 0 and repeats iteration 0: kernels need dummy iterations and padded memory.</li>
<li>Loop-carried values must be a single add (running sums, not resets).</li>
</ul>
</div>
</div>''', ['results/step0/env.txt', 'results/step0/cgrame_smoke.json', 'results/step0/cgrame_capabilities.md']))

  # step 1
  act = num['activations']
  S.append(slide('Step 1 · Golden model', 'A bit-accurate reference everything must match', f'''
<div class="cols">
<table class="data">
<thead><tr><th>Value</th><th>Format</th></tr></thead>
<tbody>
<tr><td>x (input)</td><td>Q4.11, 16-bit</td></tr>
<tr><td>W, b (weights, bias)</td><td>Q2.13, 16-bit</td></tr>
<tr><td>h (state)</td><td>Q0.15, 16-bit</td></tr>
<tr><td>accumulator</td><td>Q7.24, 32-bit (plain 16×16 products)</td></tr>
<tr><td>gate pre-activations</td><td>Q4.11, rounded and saturated</td></tr>
</tbody></table>
<ul>
<li><b>tanh:</b> 128-segment piecewise-linear table; max error {act['tanh_max_err']:.1e} (limit {num['limits']['tanh']:.0e}).</li>
<li><b>sigmoid</b> = (1 + tanh(x/2)) / 2, same table; max error {act['sigmoid_max_err']:.1e}.</li>
<li>The float reference matches DreamerV3's own step within {num['dreamer_core']['max_abs_diff']:.1e}.</li>
<li>One YAML file generates the constants for Python, SystemVerilog and C.</li>
</ul>
</div>''', ['results/step1/numerics.json', 'params/gru_params.yaml']))

  # step 2a: why train
  S.append(slide('Step 2 · Workload', 'Why we trained DreamerV3 first', f'''
<div class="cols">
<ul class="small">
<li><b>Not for bit-exactness:</b> the RTL matches the golden model on any weights, and the {vs['directed']['files']} directed test vectors are synthetic.</li>
<li><b>Real value ranges</b> size the fixed-point formats: the largest |x| is {rng['max_abs_x_closed_loop']:.2f} (format limit 16), |W| {rng['max_abs_w']:.2f} (limit 4), and the largest accumulator partial sum {rng['max_abs_acc_partial_closed_loop']:.1f} (limit 128).</li>
<li><b>Real dynamics</b> show what fixed point costs: rounding errors compound over 15-step rollouts, and a few real rollouts amplify them chaotically. Random weights would not.</li>
<li><b>The real workload:</b> the spec asks for RTL verified on data from an actual trained agent.</li>
<li>The CPU and H100 baseline is plain inference timing of the same step; it does not depend on the weights.</li>
</ul>
<div class="flowv">
<div class="box">Train DreamerV3 on walker-walk: {d['train']['episodes']} episodes, mean return {d['train']['first']} → {d['train']['last']}</div><div class="down">↓</div>
<div class="box">Checkpoint at env step {n(d['train']['ckpt'])}: export W, b of the 8 blocks and the host layers</div><div class="down">↓</div>
<div class="box">Run the trained agent: {vs['imagine']['files']} imagination rollouts and {vs['observe']['files']} observed steps, recording x, h, z, a and the float result</div><div class="down">↓</div>
<div class="box strong">Golden model in a closed loop → the expected h for the RTL; the float result → the accuracy report</div>
</div>
</div>''', ['results/step2/train_curve.md', 'results/step2/range_summary.json', 'results/step2/vector_set.json']))

  # step 2b: accuracy
  S.append(slide('Step 2 · Workload', 'The accuracy cost of fixed point', f'''
<div class="tiles three">
{tile('One step, fixed vs float', f"{acc['one_step']:.5f}", f"max error over {acc['one_step_steps']} steps; target ≤ 2⁻⁹ = {tg['one_step']:.5f}")}
{tile('15-step closed loop, median', f"{acc['rollout_median']:.5f}", f"over {acc['rollout_files']} rollouts; target ≤ 2⁻⁶ = {tg['rollout_median']:.4f}")}
{tile('15-step closed loop, worst', f"{acc['rollout_max']:.4f}", f"target ≤ 2⁻⁵ = {tg['rollout_every']:.4f}")}
</div>
<ul class="spaced small">
<li><b>Error</b> = the largest |h<sub>fixed</sub> − h<sub>float</sub>| over every h value (h lies between −1 and 1); lower is better.</li>
<li><b>One step:</b> fixed and float start from the same h. <b>Closed loop:</b> the fixed-point h is fed back for 15 steps, as on the hardware, so errors compound.</li>
<li><b>Vectors:</b> {vs['imagine']['files'] + vs['observe']['files'] + vs['directed']['files']} files: {vs['imagine']['files']} imagination rollouts, {vs['observe']['files']} observed steps, {vs['directed']['files']} directed edge cases (saturation, extremes).</li>
<li><b>Baseline</b>, one block step at batch 1 (float32): {base[('cpu', 'block', 1)]:.2f} µs on a server CPU, {base[('cuda', 'block', 1)]:.1f} µs on an H100.</li>
</ul>''', ['results/step2/accuracy.json', 'results/step2/vector_set.json', 'results/step2/baseline.json']))

  # step 3: kernels
  S.append(slide('Step 3 · Kernels and mapping', 'The step rewritten as C that CGRA-ME can map', f'''
<div class="cols">
<ul>
<li><b>Restructured C:</b> byte addresses, branch-free saturation, running sums for the dot products, a dummy first iteration and padded regions.</li>
<li><b>Split per array:</b> CGRA-ME maps one loop at a time, and the full gate loop maps on neither kind of array, so the step runs as a schedule of kernels, each configured in turn.</li>
<li>Natively the C is bit-exact with the golden model in all 3 splits: {nat['micro']['block_steps']:,} block steps each, {nat['micro']['mismatched'] + nat['split']['mismatched'] + nat['full']['mismatched']} mismatches.</li>
<li>Each mapping is simulated on CGRA-ME's own RTL with its own bitstream: {sum(r['testbench'] == 'PASS' for r in gru_maps)} of {len(gru_maps)} GRU mappings pass.</li>
</ul>
<table class="data">
<thead><tr><th>Array</th><th>Kernel schedule of one block step</th></tr></thead>
<tbody>
{''.join(f'<tr><td>{NAME[a]}</td><td class="sched">{schedule_text(man[a])}</td></tr>' for a in ARCHS)}
</tbody></table>
</div>''', ['results/step3/native_check.json', 'results/step3/mapping.csv', 'results/step3/attempts.csv', 'rtl/generated/<arch>/manifest.json']))

  # step 3: the two 4x4 architectures side by side
  h4, g4, h8f = F['hycube4'], F['gru4'], F['hycube8']
  S.append(slide('Step 3 · Architectures', 'HyCUBE 4×4 vs <code>gru</code> 4×4: same size, different PEs', f'''
<div class="cmp2">
<div class="archcol"><div class="subhead">HyCUBE 4×4 (CGRA-ME's built-in, unmodified)</div>
<div class="archrow">{array_grid('hycube')}
<ul class="tiny">
<li>{h4['pes']} identical PEs: an ALU (add, sub, mul, logic, shifts, compare), registers, and a crossbar to the N, E, S and W neighbours.</li>
<li>{h4['mem']} memory ports, left column only; {h4['io']} IO pins.</li>
<li>s + x·w takes two ALU operations; tanh and sigmoid take many, plus two table loads.</li>
<li>Our step: <b>{h4['runs']} kernel runs, {h4['loads']} configuration loads</b>, {h4['contexts']} contexts.</li>
</ul></div></div>
<div class="archcol"><div class="subhead"><code>gru</code> 4×4 (ours: <code>cgra/archs/GruArch.cpp</code>)</div>
<div class="archrow">{array_grid('gru')}
<ul class="tiny">
<li>The same PEs and crossbar, plus <b>MAC PEs</b> (left): a multiplier feeds the ALU, so one PE can compute s + x·w per cycle.</li>
<li><b>ACT PEs</b> (right): <code>act16</code> is tanh or sigmoid (table in a ROM), <code>rsat16</code> rounds, shifts and saturates; one operation each.</li>
<li>{g4['mem']} memory ports, both sides of every row; {g4['io']} IO pins.</li>
<li>Our step: <b>{g4['runs']} kernel runs, {g4['loads']} configuration loads</b>, {g4['contexts']} contexts.</li>
</ul></div></div>
</div>
<p class="caption2">Both go through the same CGRA-ME flow (mapper, Verilog, bitstreams). HyCUBE 8×8 is the 4×4 design scaled up: {h8f['pes']} PEs, {h8f['mem']} memory ports, {h8f['io']} IO pins.</p>''',
                   ['cgra/archs/GruArch.cpp', 'rtl/generated/<arch>/manifest.json']))

  # the kernel's dataflow
  S.append(slide('Step 3 · Dataflow', 'Inside one block step: how the dependencies flow', f'''
{dataflow_html()}
<p class="caption2">Each g needs all 64 products of its column, so the multiply-accumulate finishes before any gate starts. r must come before c; u does not depend on r or c; the blend needs c, u and the old h. Under each operation: the kernel that computes it on HyCUBE and on <code>gru</code> (names without the <code>gru_</code> prefix).</p>''',
                   ['docs/RSSM_team_plan.md §2', 'rtl/generated/<arch>/manifest.json']))

  # step 3: where each kernel's ops run, on gru 4x4 and on HyCUBE 4x4
  P = m['place']
  g, hy = P['gru4'], P['hycube4']
  units = lambda v, unit=None, op=None: sum(1 for c in v['cells'].values() for _, u, o in c['ops']  # noqa: E731
                                            if (unit is None or u == unit) and (op is None or o == op))
  gm = g['gru_mac']
  gate_x = next(r for r in d['attempts'] if r['kernel'] == 'gru_gate_x')
  panels = ''.join(place_panel(k, v, 'gru', True, cell=60, side=32, edge=12) for k, v in g.items())
  S.append(slide('Step 3 · Placement', 'Where each <code>gru</code> kernel runs on <code>gru</code> 4×4', f'''
<div class="pwrap">{panels}</div>
<ul class="tiny spacedtop">
<li><b>ACT column:</b> <code>act16</code> and <code>rsat16</code> run only on the right-column ACT PEs: {units(g['gru_gate_r_x'], 'ACT')} in <code>gate_r</code>, {units(g['gru_gate_h_x'], 'ACT')} in <code>gate_h</code>. On HyCUBE each becomes a chain of ALU ops (next slide).</li>
<li><b>MAC column:</b> {units(gm, 'MUL', 'mul')} of <code>gru_mac</code>'s {units(gm, op='mul')} multiplies runs on a MAC PE's multiplier (underlined); the mapper puts the rest on ALUs, which multiply too, and uses the multipliers' adder for adds. It does not seek out the fused s + x·w.</li>
<li><b>Memory ports:</b> a <code>gru_mac</code> iteration makes {units(gm, op='load')} loads and {units(gm, op='store')} stores, on {gm['summary']['mem_ports_used']} of the 8 ports; HyCUBE 4×4 did not map this three-gate MAC. The unsplit gate ({gate_x['mem_ops']} memory ops) did not place either, hence <code>gate_r</code> + <code>gate_h</code>.</li>
</ul>
<p class="caption2 small">Lines 0, 1, 2: contexts (cycles within the II). × multiply · + add · − subtract · &lt;&lt; &gt;&gt; shifts · &amp; and · act, rsat: the custom ops · ld, st: load, store · route: the PE only passes values · constants not shown · hover a cell for its ops.</p>''', ['results/step3/placement.json', 'results/step3/attempts.csv']))

  S.append(trace_slide(m))

  panels = ''.join(place_panel(k, v, 'hycube', False, cell=40, side=22, edge=14, gap=3) for k, v in hy.items())
  ops_txt = ', '.join(f"<code>{short(k)}</code> {v['summary']['ops']} (II {v['ii']})" for k, v in hy.items())
  S.append(slide('Step 3 · Placement', 'Where the micro-kernels run on HyCUBE 4×4', f'''
<div class="pwrap five">{panels}</div>
<ul class="tiny spacedtop">
<li><b>Every PE is the same,</b> so tanh, sigmoid, rounding and saturation become chains of ALU ops (shifts, masks, adds). Ops per kernel: {ops_txt}.</li>
<li><b>Memory only through the left column:</b> {', '.join(f"<code>{short(k)}</code> {v['summary']['mem_ports_used']}" for k, v in hy.items())} of the {F['hycube4']['mem']} ports used; loads and stores reach them through the left-column PEs.</li>
<li><b>IO pins</b> (top, bottom, right) carry the micro-kernels' base-address inputs (<code>in</code>).</li>
<li><b>Five kernels, 11 runs per block step:</b> each change of kernel reloads the configuration, the cost in the cycle timeline (Step 5).</li>
<li class="muted">Each PE lists every op it runs, over all contexts; hover a cell for the details. HyCUBE 8×8's placements: <code>results/step3/placement.md</code>.</li>
</ul>''', ['results/step3/placement.json']))

  # step 4
  S.append(slide('Step 4 · RTL integration', '<code>gru_block</code>: one block step per start pulse', f'''
<div class="cols">
<div class="blockdiag">
<div class="row"><div class="box">Host port<br><span class="muted">W, b, x, h, tanh table</span></div><div class="arrow">→</div>
<div class="box">Scratchpad<br><span class="muted">{n(syn['gru4']['scratchpad']['bytes'])} B</span></div><div class="arrow">⇄</div>
<div class="box strong">CGRA-ME array<br><span class="muted">generated Verilog, unmodified</span></div></div>
<div class="row"><div class="box">Configuration ROM<br><span class="muted">one bitstream per kernel</span></div><div class="arrow">→</div>
<div class="box">Scan chain<br><span class="muted">1 bit per cycle</span></div><div class="arrow">→</div>
<div class="into"><span class="arrow">↑</span><span class="muted">configures the array</span></div></div>
<div class="fsm"><span>IDLE</span>→<span>LOAD</span>→<span>RUN</span>→<span>TAIL</span>→<span>STOP</span>→ next run, or <span>done</span></div>
</div>
<ul>
<li>One array per architecture, generated for the largest II; each kernel's bitstream is re-packed to it ({', '.join(f"{NAME[a]} {n(man[a]['cfg_bits'])}" for a in ARCHS)} chain bits).</li>
<li>A run ends at its first store into padding, plus a fixed drain tail.</li>
<li>Checks: Verilator lint ({sum(r['warnings'] for r in d['lint']['rows'])} warnings), all {len(d['shared']['rows'])} kernels on the shared arrays, a bit-exact smoke step, and {prot_checks} host-protocol edge cases on every array.</li>
</ul>
</div>''', ['rtl/generated/<arch>/manifest.json', 'results/step4/lint.json', 'results/step4/shared_array.json', 'results/step4/protocol.json']))

  # step 5a: verification, and what its numbers mean
  cyc_txt = ' · '.join(f'{NAME[a]} {n(cyc[a]["rtl_start_to_done"])}' for a in ARCHS)
  vrows = [
      ('Vector files, steps', 'Every committed vector file replayed as one closed-loop rollout on block 0; the host never rewrites h',
       f"{reg['gru4']['files']} files, {reg['gru4']['steps']} steps per array", 'more: more coverage'),
      ('h words checked', 'Every h value after every step, compared with the golden model (64 per step)',
       f"{reg['gru4']['checked']:,} per array; {words:,} with all 8 blocks", 'more: more coverage'),
      ('Mismatches', 'h values that differ from the golden model in any bit', '0 on every array', 'must be 0'),
      ('Start-to-done cycles', 'One block step, from start to done; the same in every step, since the schedule is static',
       cyc_txt, 'lower'),
      ('RTL ÷ model', "Measured cycles over Step 3's analytical estimate, which leaves out the pipeline fill and drain tails",
       f"{1 + min(agree) / 100:.3f} – {1 + max(agree) / 100:.3f}", 'close to 1'),
  ]
  vt = ''.join(f'<tr><td><b>{a}</b></td><td>{b}</td><td>{c}</td><td class="better">{dd}</td></tr>' for a, b, c, dd in vrows)
  S.append(slide('Step 5 · Verification', 'Is the RTL right? Bit-exact against the golden model', f'''
<table class="data verify"><thead><tr><th>Number</th><th>What it means</th><th>Result</th><th>Better</th></tr></thead><tbody>{vt}</tbody></table>
<p class="caption2">Bit-exact means the hardware computes exactly the spec's fixed-point step: the golden model is the reference, and Step 2 measured how far that step is from float. The regression runs in Verilator with cocotb on each array's generated RTL.</p>''',
                   ['results/step5/regression.json', 'results/step5/regression_8blocks_<arch>.json', 'results/step5/cycles.csv']))

  # step 5b: where the cycles go
  defs = [
      ('Configuration load', "One kernel's bitstream shifted into the array's scan chain, 1 bit per cycle, with the array idle; once per change of kernel. Cycles = loads × chain bits.", 'lower: no computing happens'),
      ('Kernel run', 'The array executing one kernel: II × its iterations, plus the pipeline filling.', 'lower: a lower II or fewer runs'),
      ('Controller overhead', 'After each run: II, a drain tail of 8·II + 64 cycles so the last stores land, and 1 stop cycle.', 'lower: fewer runs'),
      ('Start to done', 'One block step: the three added up. With host transfers: + 128 cycles to write x and read h.', 'lower'),
      ('Configuration share', 'Configuration cycles ÷ start to done.', 'lower: more of the time is computing'),
  ]
  dt = ''.join(f'<tr><td><b>{a}</b></td><td>{b}</td><td class="better">{c}</td></tr>' for a, b, c in defs)
  S.append(slide('Step 5 · Cycles', 'Where the cycles of one block step go', f'''
{timeline_svg(m)}
<table class="data defs"><thead><tr><th>Term</th><th>What it is</th><th>Better</th></tr></thead><tbody>{dt}</tbody></table>''',
                   ['results/step5/cycles.csv', 'results/step4/shared_array.json', 'rtl/generated/<arch>/manifest.json']))

  # step 5c: the comparison table
  S.append(slide('Step 5 · Evaluation', '<code>gru</code> 4×4 vs HyCUBE 4×4 and 8×8', f'''
{compare_table(m)}
<p class="caption2 small">Bold: the best value in each row. Block step at the clock bound = cycles with host transfers × the slowest module path (a lower bound).</p>''',
                   ['results/step5/cycles.csv', 'results/step5/synth.json', 'rtl/generated/<arch>/manifest.json']))

  # step 6
  S.append(slide('Step 6 · Reproduction and audit', 'One command re-checks everything', f'''
<div class="cols">
<ul>
<li><code>make reproduce-fast</code>: setup check, then <code>verify-step0</code> … <code>verify-step5</code> from committed inputs, {d['rep']['total_wall_s']:,} s; <code>make verify-step6</code> runs it in a fresh clone.</li>
<li>A script checks that every result number in the write-up cites its <code>results/</code> file.</li>
</ul>
<div>
<div class="subhead">Bugs found by verifying</div>
<ul class="small">
<li>CGRA-ME's ILPMapper could route a value from the previous iteration: patched.</li>
<li>The Step 0 harness accepted stray writes during configuration.</li>
<li>Final audit: a 32-bit rounding limit now guarded; drain-tail overlap between kernels now checked; host-protocol tests added. No committed result changed.</li>
</ul>
</div>
</div>''', ['results/step6/reproduce_fast.json', 'docs/WRITEUP.md']))

  # takeaways
  S.append(slide('Takeaways', 'What we learned, and what would come next', f'''
<div class="cols">
<div>
<div class="subhead">Results</div>
<ul class="small">
<li>A workload-specialized CGRA beats a generic one of the same size: {speed:.2f}× fewer cycles, {axc:.2f} area × cycles, {axt:.2f} area × time.</li>
<li>CGRA-ME's 1-bit scan chain dominates: {share['hycube4']:.1f}% (HyCUBE 4×4), {share['hycube8']:.1f}% (8×8), {share['gru4']:.1f}% (gru) of a block step.</li>
<li>Bit-exact from the trained model's data to the generated RTL on all three arrays.</li>
<li>Against a CPU and a GPU (float32, batch 1): ≥ {bound['gru4']:.1f} µs per block step on one array, against {base[('cpu', 'block', 1)]:.2f} µs (CPU) and {base[('cuda', 'block', 1)]:.1f} µs (H100). The CGRA's case would rest on area and energy; energy was not measured.</li>
</ul>
</div>
<div>
<div class="subhead">Next</div>
<ul class="small">
<li>Cheaper configuration: a wider port, or double-buffered bitstreams loading while a kernel runs.</li>
<li>Run each kernel over all 8 blocks before switching, to amortize every load 8 times.</li>
<li>Place and route with real SRAM, for the clock period and energy.</li>
<li>The larger size12m preset, with weights streamed from off-array memory.</li>
</ul>
</div>
</div>''', ['results/step5/cycles.csv', 'results/step5/synth.json', 'results/step2/baseline.json']))
  return S


CSS = """
:root { color-scheme: light; --page:#f9f9f7; --surface:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --muted:#898781;
  --grid:#e1e0d9; --axis:#c3c2b7; --ring:rgba(11,11,11,.10); --accent:#2a78d6; --chip:#eef3fa;
  --s1:#2a78d6; --s2:#eb6834; --s3:#1baf7a; --mac:#dbe8f9; --act:#fbe3d8; }
@media (prefers-color-scheme: dark) { :root:where(:not([data-theme="light"])) { color-scheme: dark; --page:#0d0d0d;
  --surface:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --muted:#898781; --grid:#2c2c2a; --axis:#383835;
  --ring:rgba(255,255,255,.10); --accent:#3987e5; --chip:#23262b; --s1:#3987e5; --s2:#d95926; --s3:#199e70;
  --mac:#1d2f47; --act:#46261a; } }
:root[data-theme="dark"] { color-scheme: dark; --page:#0d0d0d; --surface:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7;
  --muted:#898781; --grid:#2c2c2a; --axis:#383835; --ring:rgba(255,255,255,.10); --accent:#3987e5; --chip:#23262b;
  --s1:#3987e5; --s2:#d95926; --s3:#199e70; --mac:#1d2f47; --act:#46261a; }
html, body { margin:0; height:100%; background:var(--page); color:var(--ink);
  font-family:system-ui, -apple-system, "Segoe UI", sans-serif; }
.slide { width:1280px; height:720px; box-sizing:border-box; padding:52px 72px 60px; background:var(--surface);
  position:absolute; left:50%; top:50%; transform:translate(-50%, -50%) scale(var(--scale, 1));
  box-shadow:0 0 0 1px var(--ring); display:none; flex-direction:column; overflow:hidden; }
.slide.active { display:flex; }
.kicker { font-size:15px; font-weight:600; color:var(--accent); margin-bottom:10px; }
h1 { font-size:38px; line-height:1.15; font-weight:650; margin:0 0 28px; letter-spacing:-.01em; }
h1.big { font-size:54px; max-width:1000px; margin-top:120px; }
.sub { font-size:23px; color:var(--ink2); max-width:980px; line-height:1.4; margin:0 0 48px; }
ul { margin:0; padding-left:1.1em; font-size:21px; line-height:1.42; }
li { margin:0 0 12px; } li::marker { color:var(--muted); }
ul.small { font-size:18px; } ul.small li { margin-bottom:9px; }
ul.spaced { margin-top:30px; }
b { font-weight:600; }
.muted { color:var(--muted); }
.subhead { font-size:15px; font-weight:600; color:var(--ink2); margin:2px 0 12px; }
code { font-family:ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size:.86em; background:var(--chip);
  padding:1px 5px; border-radius:4px; }
.foot { position:absolute; left:72px; right:72px; bottom:20px; display:flex; justify-content:space-between; gap:24px;
  font-size:12px; color:var(--muted); }
.foot code { background:none; padding:0; font-size:11.5px; color:var(--muted); }
.cols { display:grid; grid-template-columns:1fr 1fr; gap:52px; align-items:start; }
.cols.wide-left { grid-template-columns:780px 1fr; gap:36px; }
.tiles { display:grid; gap:16px; } .tiles.three { grid-template-columns:repeat(3, 1fr); }
.tiles.four { grid-template-columns:repeat(4, 1fr); } .tiles.four .value { font-size:29px; }
.tile { border:1px solid var(--grid); border-radius:10px; padding:16px 18px; }
.tile .label { font-size:15px; color:var(--ink2); }
.tile .value { font-size:34px; font-weight:600; margin-top:6px; letter-spacing:-.01em; }
.tile .note { font-size:14px; color:var(--muted); margin-top:6px; line-height:1.35; }
table.data { border-collapse:collapse; font-size:18px; width:100%; }
table.data th { text-align:left; font-weight:600; color:var(--ink2); border-bottom:1px solid var(--axis); padding:6px 12px 6px 0; }
table.data td { border-bottom:1px solid var(--grid); padding:8px 12px 8px 0; vertical-align:top; }
table.data .num { text-align:right; font-variant-numeric:tabular-nums; }
table.data.compact { font-size:14px; margin-top:10px; } table.data.compact td, table.data.compact th { padding:5px 10px 5px 0; }
td.sched { font-size:16px; line-height:1.6; } td.sched .k { white-space:nowrap; } table.data td:first-child { white-space:nowrap; }
.steps { display:grid; grid-template-columns:repeat(7, 1fr); gap:12px; }
.step { border:1px solid var(--grid); border-radius:10px; padding:14px 14px 16px; }
.step .num { width:30px; height:30px; border-radius:50%; background:var(--accent); color:#fff; font-weight:600;
  display:grid; place-items:center; font-size:16px; }
.step .t { font-weight:600; font-size:18px; margin-top:12px; } .step .d { font-size:14px; color:var(--ink2); margin-top:6px; line-height:1.35; }
.flowv { display:flex; flex-direction:column; align-items:stretch; }
.box { border:1px solid var(--axis); border-radius:8px; padding:12px 16px; font-size:18px; line-height:1.35; background:var(--surface); }
.box.strong { border-color:var(--accent); }
.into { display:flex; flex-direction:column; align-items:center; font-size:14px; line-height:1.2; }
.down { text-align:center; color:var(--muted); font-size:20px; line-height:1.4; }
.blockdiag .row { display:grid; grid-template-columns:1fr 34px 1fr 34px 1fr; align-items:center; margin-bottom:18px; }
.blockdiag .box { font-size:16px; text-align:center; }
.arrow { text-align:center; color:var(--muted); font-size:22px; }
.fsm { margin-top:10px; font-size:15px; color:var(--muted); }
.fsm span { display:inline-block; border:1px solid var(--axis); border-radius:14px; padding:3px 10px; margin:0 4px;
  color:var(--ink); font-size:14px; }
.legend { display:flex; gap:22px; font-size:14px; color:var(--ink2); margin:0 0 6px 112px; }
.key { display:inline-flex; align-items:center; gap:7px; }
.sw { width:12px; height:12px; border-radius:3px; display:inline-block; }
.sw.s1, .seg.s1 { background:var(--s1); fill:var(--s1); } .sw.s2, .seg.s2 { background:var(--s2); fill:var(--s2); }
.sw.s3, .seg.s3 { background:var(--s3); fill:var(--s3); }
svg.chart { display:block; overflow:visible; }
svg .grid { stroke:var(--grid); stroke-width:1; }
svg .tick { fill:var(--muted); font-size:12px; font-variant-numeric:tabular-nums; }
svg .rowlabel { fill:var(--ink2); font-size:15px; } svg .total { fill:var(--ink); font-size:15px; font-weight:600; }
svg .hit { fill:transparent; cursor:default; outline:none; }
svg .hit:hover, svg .hit:focus-visible { fill:var(--ink); fill-opacity:.08; }
.caption2.small { font-size:13.5px; margin-top:8px; }
.caption2 { font-size:15px; color:var(--ink2); line-height:1.45; margin:14px 0 0; max-width:1100px; }
ul.tiny { font-size:14.5px; line-height:1.38; padding-left:1em; } ul.tiny li { margin-bottom:7px; }
/* dataflow graph */
.dfg { position:relative; }
.dfedges { position:absolute; left:0; top:0; overflow:visible; }
.edge { fill:none; stroke:var(--muted); stroke-width:1.5; } .ahead { fill:var(--muted); }
.dfnode { position:absolute; box-sizing:border-box; border:1px solid var(--axis); border-radius:8px; background:var(--surface);
  display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center; padding:4px 8px; }
.dfnode.in { background:var(--chip); border-color:transparent; }
.dfnode .main { font-size:15px; font-weight:600; line-height:1.2; }
.dfnode .det { font-size:12.5px; color:var(--ink2); margin-top:6px; line-height:1.3; }
.dfnode .tags { font-size:11.5px; color:var(--ink2); margin-top:5px; line-height:1.35; font-family:ui-monospace, SFMono-Regular, Menlo, monospace; }
.dfnode .tags span { color:var(--muted); font-family:system-ui, -apple-system, "Segoe UI", sans-serif; }
.dflabel { position:absolute; transform:translate(-50%, -100%); font-size:13px; color:var(--ink2); white-space:nowrap;
  background:var(--surface); padding:0 3px; line-height:1.2; }
/* the two 4x4 arrays */
.cmp2 { display:grid; grid-template-columns:1fr 1fr; gap:40px; }
.archrow { display:grid; grid-template-columns:auto 1fr; gap:18px; align-items:start; }
.agrid { display:grid; grid-template-columns:20px repeat(4, 46px) 20px; grid-template-rows:20px repeat(4, 46px) 20px; gap:5px; }
.cell { border-radius:5px; display:grid; place-items:center; font-size:10.5px; color:var(--muted); }
.cell.side { writing-mode:vertical-rl; }
.cell.pe, .cell.mac, .cell.act { border:1px solid var(--axis); color:var(--ink); font-weight:600; font-size:13px; }
.cell.mac { background:var(--mac); } .cell.act { background:var(--act); }
.cell.mem { background:var(--chip); color:var(--ink2); }
.cell.io { border:1px solid var(--grid); }
.cell.corner { visibility:hidden; }
/* tables with explanations */
table.cmp { font-size:14px; } table.cmp td, table.cmp th { padding:2px 12px 2px 0; line-height:1.35; }
table.cmp tr.section td { font-weight:600; color:var(--accent); font-size:13px; padding-top:6px; border-bottom:1px solid var(--axis); }
td.better, th.better { color:var(--ink2); font-size:.92em; white-space:nowrap; }
table.verify { font-size:16px; } table.verify td { padding:9px 14px 9px 0; }
table.defs { font-size:14.5px; margin-top:12px; } table.defs td, table.defs th { padding:5px 14px 5px 0; }
svg .seglabel { fill:var(--ink2); font-size:11px; }
.pwrap { display:flex; gap:28px; } .pwrap.five { gap:10px; }
.ppanel { display:flex; flex-direction:column; gap:6px; }
.phead { font-size:14px; } .pwrap.five .phead { font-size:12.5px; }
.pgrid { display:grid; }
.pcell { border-radius:5px; font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:11px; line-height:1.3;
  display:flex; flex-direction:column; justify-content:center; align-items:center; text-align:center; color:var(--ink); }
.pcell.pe { border:1px solid var(--axis); } .pcell.mac { background:var(--mac); } .pcell.act { background:var(--act); }
.pcell.mem { background:var(--chip); font-size:10px; } .pcell.io { border:1px solid var(--grid); font-size:9px; }
.pcell.idle { color:var(--muted); opacity:.45; } .pcell.corner { visibility:hidden; }
.pcell i { font-style:normal; color:var(--muted); margin-right:4px; } .pcell u { text-decoration-thickness:1.5px; text-underline-offset:2px; }
.pcell .rt { color:var(--muted); font-family:system-ui, -apple-system, "Segoe UI", sans-serif; font-size:10.5px; }
.pgrid.compact .pcell { font-size:9.5px; line-height:1.2; padding:1px; word-spacing:-1px; }
.pgrid.compact .pcell.mem, .pgrid.compact .pcell.io { font-size:8.5px; }
ul.spacedtop { margin-top:14px; }
.tracewrap { display:grid; grid-template-columns:auto 1fr; gap:36px; align-items:start; }
.tracegrid { position:relative; } .traceov { position:absolute; left:0; top:0; overflow:visible; pointer-events:none; }
.trace { stroke-width:2.5; stroke-linecap:round; opacity:.9; }
.trace.s1, .tr-s1 { stroke:var(--s1); fill:var(--s1); } .trace.s2, .tr-s2 { stroke:var(--s2); fill:var(--s2); }
.trace.s3, .tr-s3 { stroke:var(--s3); fill:var(--s3); }
ol.steps-ol { margin:0 0 12px; padding-left:1.3em; font-size:15.5px; line-height:1.42; } ol.steps-ol li { margin-bottom:8px; }
.tip { position:fixed; z-index:10; pointer-events:none; background:var(--surface); color:var(--ink);
  border:1px solid var(--axis); border-radius:6px; padding:6px 9px; font-size:13px; box-shadow:0 2px 8px rgba(0,0,0,.12); }
.pageno { display:flex; align-items:center; gap:8px; white-space:nowrap; }
.pageno button { font:inherit; font-size:14px; line-height:1; color:var(--ink2); background:var(--surface);
  border:1px solid var(--axis); border-radius:5px; padding:2px 7px; cursor:pointer; }
@media print {
  @page { size:1280px 720px; margin:0; }
  html, body { background:#fff; height:auto; }
  .slide { display:flex !important; position:relative; left:auto; top:auto; transform:none; box-shadow:none;
    break-after:page; page-break-after:always; }
  .pageno button, .tip { display:none !important; }
}
"""

JS = """
(() => {
  const slides = [...document.querySelectorAll('.slide')];
  const tip = document.querySelector('.tip');
  let cur = 0;
  slides.forEach((s, i) => {
    const p = s.querySelector('.pageno');
    const prev = document.createElement('button'), next = document.createElement('button');
    prev.textContent = '‹'; prev.setAttribute('aria-label', 'Previous slide'); prev.addEventListener('click', () => show(cur - 1));
    next.textContent = '›'; next.setAttribute('aria-label', 'Next slide'); next.addEventListener('click', () => show(cur + 1));
    p.append(prev, document.createTextNode(`${i + 1} / ${slides.length}`), next);
  });
  function show(i) {
    cur = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach((s, j) => s.classList.toggle('active', j === cur));
    history.replaceState(null, '', `#${cur + 1}`);
    tip.hidden = true;
  }
  function fit() {
    const s = Math.min(innerWidth / 1280, innerHeight / 720);
    document.documentElement.style.setProperty('--scale', s.toFixed(4));
  }
  addEventListener('resize', fit);
  addEventListener('keydown', (ev) => {
    if (ev.altKey || ev.ctrlKey || ev.metaKey) return;
    const k = ev.key;
    if (k === 'ArrowRight' || k === 'PageDown' || (k === ' ' && !ev.shiftKey)) { show(cur + 1); ev.preventDefault(); }
    else if (k === 'ArrowLeft' || k === 'PageUp' || (k === ' ' && ev.shiftKey)) { show(cur - 1); ev.preventDefault(); }
    else if (k === 'Home') show(0);
    else if (k === 'End') show(slides.length - 1);
    else if (k === 't' || k === 'T') {
      const dark = getComputedStyle(document.documentElement).colorScheme === 'dark';
      document.documentElement.dataset.theme = dark ? 'light' : 'dark';
    }
  });
  function place(text, x, y) {
    tip.textContent = text;
    tip.hidden = false;
    const w = tip.offsetWidth;
    tip.style.left = `${Math.min(x + 14, innerWidth - w - 8)}px`;
    tip.style.top = `${y + 14}px`;
  }
  document.addEventListener('pointermove', (ev) => {
    const t = ev.target.closest && ev.target.closest('[data-tip]');
    if (t) place(t.dataset.tip, ev.clientX, ev.clientY); else tip.hidden = true;
  });
  document.addEventListener('focusin', (ev) => {
    const t = ev.target.closest && ev.target.closest('[data-tip]');
    if (t) { const r = t.getBoundingClientRect(); place(t.dataset.tip, r.left, r.bottom); }
  });
  document.addEventListener('focusout', () => { tip.hidden = true; });
  fit();
  show((parseInt(location.hash.slice(1), 10) || 1) - 1);
})();
"""


def render(d):
  body = '\n'.join(slides(d))
  return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>world-model-cgra: DreamerV3's GRU step on CGRAs</title>
<!-- Generated by scripts/make_slides.py from results/ (do not edit; run: make slides). -->
<style>{CSS}</style>
</head>
<body>
<main class="deck">
{body}
</main>
<div class="tip" role="tooltip" hidden></div>
<script>{JS}</script>
</body>
</html>
'''


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--check', action='store_true', help='exit 1 if docs/slides.html is out of date')
  args = ap.parse_args()
  text = render(load())
  if args.check:
    ok = OUT.is_file() and OUT.read_text() == text
    print(f"make_slides --check: {OUT.relative_to(REPO)} {'up to date' if ok else 'is stale: run make slides'}")
    return 0 if ok else 1
  OUT.write_text(text)
  print(f'wrote {OUT.relative_to(REPO)} ({text.count("<section")} slides)')
  return 0


if __name__ == '__main__':
  sys.exit(main())
