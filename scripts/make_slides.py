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
sys.path.insert(0, str(REPO))
from golden import params as GP  # noqa: E402  (design parameters: B, iterations)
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
  d['dh0'] = js('step7/dynhid0_step.json')
  return d


def foot(*sources):
  return ' · '.join(f'<code>{e(s)}</code>' for s in sources)


def slide(kicker, title, body, sources=(), cls=''):
  src = f'<span>Sources: {foot(*sources)}</span>' if sources else '<span></span>'
  return (f'<section class="slide {cls}" aria-label="{e(re.sub(r"<[^>]+>", "", title))}">\n<div class="kicker">{kicker}</div>\n'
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
    ('mac', 128, 63, 150, 246, 'x<sub>k</sub> · W<sub>k</sub>',
     'running sums S<sub>r</sub>, S<sub>c</sub>, S<sub>u</sub>; S[j] − S[j−1] is output j\'s dot product, which needs all 64 inputs',
     'mac1 ×3', 'mac'),
    ('pre', 314, 63, 150, 246, '+ b, round',
     'pre<sub>g</sub> = (S<sub>g</sub>[j] − S<sub>g</sub>[j−1] + b<sub>g</sub>·2<sup>11</sup>) / 2<sup>13</sup>: g in Q4.11, for g = r, c, u',
     'pre ×3', 'gate_r, gate_h'),
    ('sr', 496, 63, 146, 66, 'r = σ(pre<sub>r</sub>)', '', 'act, rc', 'gate_r'),
    ('su', 496, 243, 146, 66, 'u = σ(pre<sub>u</sub>)', '', 'act, blend', 'gate_h'),
    ('rc', 676, 153, 130, 66, 'rc = r·pre<sub>c</sub>', '', 'rc', 'gate_r'),
    ('th', 840, 153, 130, 66, 'c = tanh(rc)', '', 'act', 'gate_h'),
    ('bl', 1004, 243, 132, 150, 'h′ = h + u·(c − h)', 'one multiply, rounded and saturated', 'blend', 'gate_h'),
]
DF_EDGES = [
    [(92, 96), (128, 96)], [(92, 186), (128, 186)],
    [(278, 96), (314, 96)], [(278, 186), (314, 186)], [(278, 276), (314, 276)], [(389, 34), (389, 63)],
    [(464, 96), (496, 96)], [(464, 186), (676, 186)], [(464, 276), (496, 276)],
    [(642, 96), (741, 96), (741, 153)], [(806, 186), (840, 186)], [(970, 186), (1070, 186), (1070, 243)],
    [(642, 276), (1004, 276)], [(92, 360), (1004, 360)], [(1070, 393), (1070, 412), (46, 412), (46, 382)],
]
DF_LABELS = [
    ('S<sub>r</sub>', 296, 92), ('S<sub>c</sub>', 296, 182), ('S<sub>u</sub>', 296, 272),
    ('pre<sub>r</sub>', 480, 92), ('pre<sub>c</sub>', 570, 182), ('pre<sub>u</sub>', 480, 272),
    ('r', 692, 92), ('rc', 823, 182), ('c', 1020, 182), ('u', 823, 272),
    ('h<sub>k</sub>: the old state, read by the blend', 548, 356), ('h′', 1088, 404),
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


# What each placed op of a traced kernel computes, in the kernel's own formula (cgra/kernels/*/*.c):
# op name (CGRA-ME's DFG, LLVM value names) -> (opcode, label, group). group None: index and address
# arithmetic (shown muted, no arrows); otherwise the sub-path of the data the op belongs to (arrows,
# coloured by group). j: the output column; S_g: gate g's running sums (see gru_mac.c).
FLOW_LABELS = {
    ('gru4', 'gru_mac'): {
        'incadd': ('add', 'k + 1', None), 'andand': ('and', 'i = k mod 64', None), 'shlshl': ('shl', '2i', None),
        'addadd': ('add', '&x[i]', None), 'i12_load': ('load', 'x[i]', 'x'), 'mulmul': ('mul', '2i·192', None),
        'shrashr': ('ashr', 'j = k / 64', None), 'shl3shl': ('shl', '2j', None), 'add2add': ('add', 'W + 2i·192', None),
        'add4add': ('add', '+ 2j', None), 'add5add': ('add', '&W_r[i][j]', None), 'add10add': ('add', '&W_c[i][j]', None),
        'add15add': ('add', '&W_u[i][j]', None),
        'i22_load': ('load', 'W_r[i][j]', 'r'), 'mul8mul': ('mul', 'x·W_r', 'r'), 'add9add': ('add', 'S_r += x·W_r', 'r'),
        'i30_load': ('load', 'W_c[i][j]', 'c'), 'mul13mul': ('mul', 'x·W_c', 'c'), 'add14add': ('add', 'S_c += x·W_c', 'c'),
        'i38_load': ('load', 'W_u[i][j]', 'u'), 'mul18mul': ('mul', 'x·W_u', 'u'), 'add19add': ('add', 'S_u += x·W_u', 'u'),
        'shl20shl': ('shl', '4j', None), 'add21add': ('add', '&S_r[j]', None), 'add23add': ('add', '&S_c[j]', None),
        'add25add': ('add', '&S_u[j]', None),
        'i47_store': ('store', 'S_r[j] ← S_r', 'r'), 'i52_store': ('store', 'S_c[j] ← S_c', 'c'),
        'i57_store': ('store', 'S_u[j] ← S_u', 'u'),
    },
    ('gru4', 'gru_gate_r_x'): {
        'indvars.iv.nextadd': ('add', 'j + 1', None), 'i2_shl': ('shl', '2j', None), 'addadd': ('add', '2(j−1)', None),
        'shl1shl': ('shl', '4j', None), 'add2add': ('add', '4(j−1)', None),
        'add3add': ('add', '&S_r[j]', None), 'add4add': ('add', '&S_r[j−1]', None), 'add6add': ('add', '&b_r[j]', None),
        'i12_load': ('load', 'S_r[j]', 'r'), 'i17_load': ('load', 'S_r[j−1]', 'r'), 'subsub': ('sub', 'S_r[j] − S_r[j−1]', 'r'),
        'i23_load': ('load', 'b_r[j]', 'r'), 'shl9shl': ('shl', 'b_r·2^11', 'r'), 'add10add': ('add', 'acc_r', 'r'),
        'xorxor': ('rsat16', 'pre_r = acc_r/2^13', 'r'), 'xor11xor': ('act16', 'r = σ(pre_r)', 'r'),
        'add12add': ('add', '&S_c[j]', None), 'add14add': ('add', '&S_c[j−1]', None), 'add17add': ('add', '&b_c[j]', None),
        'i33_load': ('load', 'S_c[j]', 'c'), 'i38_load': ('load', 'S_c[j−1]', 'c'), 'sub16sub': ('sub', 'S_c[j] − S_c[j−1]', 'c'),
        'i44_load': ('load', 'b_c[j]', 'c'), 'shl20shl': ('shl', 'b_c·2^11', 'c'), 'add21add': ('add', 'acc_c', 'c'),
        'xor22xor': ('rsat16', 'pre_c = acc_c/2^13', 'c'),
        'mulmul': ('mul', 'r·pre_c', 'rc'), 'xor23xor': ('rsat16', 'rc = r·pre_c/2^15', 'rc'),
        'add25add': ('add', '&rc[j]', None), 'i56_store': ('store', 'rc[j] ← rc', 'rc'),
    },
    ('gru4', 'gru_gate_h_x'): {
        'indvars.iv.nextadd': ('add', 'j + 1', None), 'i2_shl': ('shl', '2j', None), 'addadd': ('add', '2(j−1)', None),
        'shl1shl': ('shl', '4j', None), 'add2add': ('add', '4(j−1)', None),
        'add3add': ('add', '&S_u[j]', None), 'add4add': ('add', '&S_u[j−1]', None), 'add6add': ('add', '&b_u[j]', None),
        'i12_load': ('load', 'S_u[j]', 'u'), 'i17_load': ('load', 'S_u[j−1]', 'u'), 'subsub': ('sub', 'S_u[j] − S_u[j−1]', 'u'),
        'i23_load': ('load', 'b_u[j]', 'u'), 'shl9shl': ('shl', 'b_u·2^11', 'u'), 'add10add': ('add', 'acc_u', 'u'),
        'xorxor': ('rsat16', 'pre_u = acc_u/2^13', 'u'), 'xor11xor': ('act16', 'u = σ(pre_u)', 'u'),
        'add12add': ('add', '&rc[j]', None), 'i33_load': ('load', 'rc[j]', 'c'), 'xor15xor': ('act16', 'c = tanh(rc)', 'c'),
        'add16add': ('add', '&h[j]', None), 'i40_load': ('load', 'h[j] (old)', 'h'), 'sub19sub': ('sub', 'c − h', 'h'),
        'mulmul': ('mul', 'u·(c − h)', 'h'), 'add20add': ('add', '+ 2^14 (round)', 'h'), 'shrashr': ('ashr', '/ 2^15', 'h'),
        'add21add': ('add', 'h + u·(c − h)', 'h'), 'xor22xor': ('rsat16', 'h′ = saturate', 'h'),
        'i49_store': ('store', 'h[j] ← h′', 'h'),
    },
    ('hycube4', 'gru_mac1'): {
        'incadd': ('add', 'k + 1', None), 'andand': ('and', 'i = k mod 64', None), 'shlshl': ('shl', '2i', None),
        'addadd': ('add', '&x[i]', None), 'mulmul': ('mul', '2i·192', None), 'shrashr': ('ashr', 'j = k / 64', None),
        'shl2shl': ('shl', '2j', None), 'add3add': ('add', '2i·192 + 2j', None), 'w_base': ('input', 'w_base', None),
        'add4add': ('add', '&W_g[i][j]', None), 'shl9shl': ('shl', '4j', None), 's_base': ('input', 's_base', None),
        'add10add': ('add', '&S_g[j]', None),
        'i10_load': ('load', 'x[i]', 'g'), 'i19_load': ('load', 'W_g[i][j]', 'g'), 'mul7mul': ('mul', 'x·W_g', 'g'),
        'add8add': ('add', 'S_g += x·W_g', 'g'), 'i28_store': ('store', 'S_g[j] ← S_g', 'g'),
    },
}
GROUP_NAMES = {'x': 'x', 'r': 'r gate', 'c': 'c gate', 'u': 'u gate', 'rc': 'rc', 'h': 'blend', 'g': 'gate g'}


def fmt_label(s):
  """'S_r[j]' -> S<sub>r</sub>[j]; '2^11' -> 2<sup>11</sup>."""
  s = e(s)
  s = re.sub(r'\^(\d+)', r'<sup>\1</sup>', s)
  return re.sub(r'([A-Za-z])_([rcug])(?![a-z])', r'\1<sub>\2</sub>', s)  # gate subscripts only (not w_base)


def short_cell(cid):
  m = re.match(r'pe_c(\d)_r(\d)', cid)
  if m:
    return f'c{m.group(1)}r{m.group(2)}'
  m = re.match(r'mem(_right)?_(\d)', cid)
  if m:
    return f"{'right' if m.group(1) else 'left'} {m.group(2)}"
  m = re.match(r'io_(top|bottom|right)_(\d)', cid)
  return f'IO {m.group(1)} {m.group(2)}'


def flow(m, arch, kernel):
  """Labels, data edges and per-group op order of one placed kernel; checks the label table against the DFG."""
  v = m['place'][arch][kernel]
  ops, labels = v['ops'], FLOW_LABELS[(arch, kernel)]
  assert set(ops) == set(labels), f'{arch} {kernel}: labels for {sorted(set(labels) ^ set(ops))} do not match the DFG'
  for op, (opc, _, _) in labels.items():
    assert ops[op][3] == opc, f'{arch} {kernel} {op}: opcode {ops[op][3]}, label table says {opc}'
  data = [(a, b) for a, b, _ in v['edges'] if a != b and labels[a][2] and labels[b][2]]
  order, done = [], set()  # topological order of the data ops
  pending = [op for op in labels if labels[op][2]]
  while pending:
    for op in pending:
      if all(a in done for a, b in data if b == op):
        order.append(op)
        done.add(op)
        pending.remove(op)
        break
    else:
      raise AssertionError(f'{kernel}: data path has a cycle')
  return v, labels, data, order


def flow_grid(v, labels, arch, cell=110, cellh=86, side=74, edge=20, gap=6):
  kind = 'gru' if arch.startswith('gru') else 'hycube'
  ii, cells = v['ii'], v['cells']
  by_cell = {}
  for op, (cid, ctx, unit, _) in v['ops'].items():
    by_cell.setdefault(cid, []).append((ctx, op, unit))
  layout = [['corner'] + [f'io_top_{c}' for c in range(4)] + ['corner']]
  for r in range(4):
    layout.append([f'mem_{r}'] + [f'pe_c{c}_r{r}' for c in range(4)] + [f'mem_right_{r}' if kind == 'gru' else f'io_right_{r}'])
  layout.append(['corner'] + [f'io_bottom_{c}' for c in range(4)] + ['corner'])
  out = []
  for row in layout:
    for cid in row:
      if cid == 'corner':
        out.append('<div class="fcell corner"></div>')
        continue
      typ = 'pe' if cid.startswith('pe_') else 'mem' if cid.startswith('mem') else 'io'
      if typ == 'pe' and kind == 'gru':
        col = int(cid[4])
        typ += ' mac' if col == 0 else ' act' if col == 3 else ''
      lines = []
      for ctx, op, unit in sorted(by_cell.get(cid, [])):
        _, lab, grp = labels[op]
        mark = ' mulu' if unit == 'MUL' else ''
        lines.append(f'<div class="{"dat" if grp else "adr"}{mark}"><i>{ctx}</i>{fmt_label(lab)}</div>')
      if not lines and cid in cells and cells[cid]['routes']:
        lines.append('<div class="adr">route</div>')
      state = '' if lines else ' idle'
      out.append(f'<div class="fcell {typ}{state}">{"".join(lines)}</div>')
  widths, heights = [side] + [cell] * 4 + [side], [edge] + [cellh] * 4 + [edge]
  style = (f'grid-template-columns:{" ".join(f"{w}px" for w in widths)};'
           f'grid-template-rows:{" ".join(f"{h}px" for h in heights)};gap:{gap}px')
  return f'<div class="fgrid" style="{style}">{"".join(out)}</div>', widths, heights, gap


def flow_slide(m, arch, kernel, title, notes, sources):
  v, labels, data, order = flow(m, arch, kernel)
  grid, widths, heights, gap = flow_grid(v, labels, arch)
  xs = [sum(widths[:j]) + gap * j for j in range(6)]
  ys = [sum(heights[:i]) + gap * i for i in range(6)]
  W, H = xs[-1] + widths[-1], ys[-1] + heights[-1]

  def center(cid):
    mm = re.match(r'pe_c(\d)_r(\d)', cid)
    if mm:
      j, i = int(mm.group(1)) + 1, int(mm.group(2)) + 1
    elif cid.startswith('mem'):
      mm = re.match(r'mem(_right)?_(\d)', cid)
      j, i = (5 if mm.group(1) else 0), int(mm.group(2)) + 1
    else:
      mm = re.match(r'io_(top|bottom|right)_(\d)', cid)
      side_, n_ = mm.group(1), int(mm.group(2))
      j, i = (5, n_ + 1) if side_ == 'right' else (n_ + 1, 0 if side_ == 'top' else 5)
    return xs[j] + widths[j] / 2, ys[i] + heights[i] / 2, min(widths[j], heights[i]) / 2 - 4

  groups = []
  for op in order:
    g = labels[op][2]
    if g not in groups and g != 'x':
      groups.append(g)
  color = {g: f's{i + 1}' for i, g in enumerate(groups)}
  arrows, seen = [], set()
  for a, b in data:
    ca, cb = v['ops'][a][0], v['ops'][b][0]
    if ca == cb or (ca, cb) in seen:
      continue
    seen.add((ca, cb))
    g = labels[b][2] if labels[b][2] in color else labels[a][2]
    s = color.get(g, 's1')
    (x1, y1, r1), (x2, y2, r2) = center(ca), center(cb)
    dx, dy = x2 - x1, y2 - y1
    L = (dx * dx + dy * dy) ** 0.5
    ux, uy = dx / L, dy / L
    arrows.append(f'<line class="trace {s}" x1="{x1 + ux * r1:.1f}" y1="{y1 + uy * r1:.1f}" '
                  f'x2="{x2 - ux * (r2 + 2):.1f}" y2="{y2 - uy * (r2 + 2):.1f}" marker-end="url(#ah-{s})"/>')
  markers = ''.join(f'<marker id="ah-{s}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto">'
                    f'<path class="tr-{s}" d="M0,0 L8,4 L0,8 z"/></marker>' for s in ('s1', 's2', 's3'))
  svg = (f'<svg class="traceov" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true"><defs>{markers}</defs>'
         f'{"".join(arrows)}</svg>')
  paths = []
  for g in groups:
    ops_g = [op for op in order if labels[op][2] == g]
    paths.append(f'<li><span class="key"><i class="sw {color[g]}"></i><b>{GROUP_NAMES[g]}</b></span>: '
                 + ' → '.join(f'{fmt_label(labels[op][1])} <span class="muted">({short_cell(v["ops"][op][0])})</span>' for op in ops_g)
                 + '</li>')
  body = f'''
<div class="tracewrap">
<div><div class="tracegrid" style="width:{W}px;height:{H}px">{grid}{svg}</div>
<p class="caption2 small" style="max-width:{W}px">Each cell lists what it computes in each context (0, 1, …: the cycle within II = {v['ii']}). Bold: the data path, with arrows between cells; grey: index and address arithmetic{'; underlined: on a MAC PE’s multiplier' if arch.startswith('gru') else ''}. PE c<i>X</i>r<i>Y</i>: column <i>X</i>, row <i>Y</i>; left / right <i>n</i>: memory port of row <i>n</i>.</p></div>
<div>
<ul class="paths">{''.join(paths)}</ul>
<ul class="tiny">{''.join(f'<li>{x}</li>' for x in notes)}</ul>
</div>
</div>'''
  return slide('Step 3 · Placement', title, body, sources)


def plan_cards():
  """The seven project steps as a strip of cards."""
  steps = [('0', 'Toolchain', 'containers, CGRA-ME smoke test'), ('1', 'Golden model', 'bit-accurate fixed point'),
           ('2', 'Workload', 'trained agent, test vectors'), ('3', 'Kernels + mapping', 'C for CGRA-ME, custom array'),
           ('4', 'RTL', 'gru_block around the array'), ('5', 'Evaluation', 'regression, cycles, synthesis'),
           ('6', 'Reproduction', 'write-up, one command')]
  return ''.join(f'<div class="step"><div class="num">{s}</div><div class="t">{t}</div><div class="d">{dd}</div></div>'
                 for s, t, dd in steps)


def arch_compare_body(m):
  """HyCUBE 4x4 and gru 4x4 side by side: array drawings and facts."""
  F = m['facts']
  h4, g4, h8f = F['hycube4'], F['gru4'], F['hycube8']
  return f'''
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
<p class="caption2">Both go through the same CGRA-ME flow (mapper, Verilog, bitstreams). HyCUBE 8×8 is the 4×4 design scaled up: {h8f['pes']} PEs, {h8f['mem']} memory ports, {h8f['io']} IO pins.</p>'''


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
  cards = plan_cards()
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
  gate_x = next(r for r in d['attempts'] if r['kernel'] == 'gru_gate_x')
  mac_h4 = next(r for r in d['attempts'] if r['kernel'] == 'gru_mac' and r['arch'] == 'hycube4')
  S.append(slide('Step 3 · Kernels and mapping', 'The block step as C kernels that CGRA-ME can map', f'''
<div class="cols">
<ul class="small">
<li><b>One loop per kernel:</b> CGRA-ME maps a single innermost loop onto the array, so the step must be written as loops: the 64×192 multiply-accumulate and the 64-output gate epilogue.</li>
<li><b>Split further where they did not map:</b> the whole gate loop maps on neither array (on <code>gru</code> it has {gate_x['mem_ops']} memory ops), and the three-gate MAC not on HyCUBE 4×4 (<code>attempts.csv</code>). Kernels pass intermediate vectors through memory.</li>
<li><b>Restructured C:</b> byte addresses, branch-free saturation, running sums for the dot products, a dummy first iteration and padded regions (Step 0's findings).</li>
<li>Natively the C is bit-exact with the golden model: {nat['micro']['block_steps']:,} block steps per split, {nat['micro']['mismatched'] + nat['split']['mismatched'] + nat['full']['mismatched']} mismatches; on CGRA-ME's own RTL, {sum(r['testbench'] == 'PASS' for r in gru_maps)} of {len(gru_maps)} GRU mappings pass.</li>
</ul>
<table class="data">
<thead><tr><th>Array</th><th>Kernel schedule of one block step</th></tr></thead>
<tbody>
{''.join(f'<tr><td>{NAME[a]}</td><td class="sched">{schedule_text(man[a])}</td></tr>' for a in ARCHS)}
</tbody></table>
</div>''', ['results/step3/attempts.csv', 'results/step3/native_check.json', 'results/step3/mapping.csv', 'rtl/generated/<arch>/manifest.json']))

  runs = {a: {} for a in ARCHS}
  for a in ARCHS:
    for r in man[a]['runs']:
      runs[a][r['kernel']] = runs[a].get(r['kernel'], 0) + 1
  ki = lambda k: f"{GP.MAC_ITERS:,}" if 'mac' in k else f"{GP.GATE_ITERS}"  # noqa: E731
  krows = [
      ('gru_mac', 'gru4', 'gru_mac', 'x·W for all three gates in one loop, kept as running sums S<sub>r</sub>, S<sub>c</sub>, S<sub>u</sub>: S[j] − S[j−1] is output j\'s dot product', 'x, W → S<sub>r</sub>, S<sub>c</sub>, S<sub>u</sub>'),
      ('gru_gate_r', 'gru4', 'gru_gate_r_x', 'pre<sub>r</sub>, pre<sub>c</sub> = (S[j] − S[j−1] + b·2<sup>11</sup>) / 2<sup>13</sup>, rounded; r = σ(pre<sub>r</sub>); rc = r·pre<sub>c</sub> / 2<sup>15</sup>', 'S<sub>r</sub>, S<sub>c</sub>, b → rc'),
      ('gru_gate_h', 'gru4', 'gru_gate_h_x', 'pre<sub>u</sub> as above; u = σ(pre<sub>u</sub>); c = tanh(rc); h′ = h + u·(c − h)', 'S<sub>u</sub>, b, rc, h → h'),
      ('gru_mac1', 'hycube4', 'gru_mac1', 'one gate\'s x·W as running sums; its inputs w_base and s_base pick the gate', 'x, W<sub>g</sub> → S<sub>g</sub>'),
      ('gru_pre', 'hycube4', 'gru_pre', 'one gate\'s pre<sub>g</sub> = (S<sub>g</sub>[j] − S<sub>g</sub>[j−1] + b<sub>g</sub>·2<sup>11</sup>) / 2<sup>13</sup>, rounded', 'S<sub>g</sub>, b<sub>g</sub> → a scratch slot'),
      ('gru_act', 'hycube4', 'gru_act', 'tanh of a vector: tanh(pre<sub>r</sub>/2) and tanh(pre<sub>u</sub>/2) (halves of σ), and tanh(rc)', 'slot → slot'),
      ('gru_rc', 'hycube4', 'gru_rc', 'r = (1 + tanh(pre<sub>r</sub>/2)) / 2 = σ(pre<sub>r</sub>); rc = r·pre<sub>c</sub> / 2<sup>15</sup>', 'two slots → slot'),
      ('gru_blend', 'hycube4', 'gru_blend', 'u = (1 + tanh(pre<sub>u</sub>/2)) / 2; h′ = h + u·(c − h)', 'h, two slots → h'),
  ]
  kt = ''.join(f'<tr><td><code>{name}</code></td><td>{what}</td><td class="num">{ki(name)}</td><td>{io}</td>'
               f'<td>{NAME[a]} ×{runs[a][job]}</td></tr>' for name, a, job, what, io in krows)
  S.append(slide('Step 3 · Kernels', 'What each C kernel computes', f'''
<table class="data kernels"><thead><tr><th>Kernel (<code>cgra/kernels/</code>)</th><th>Computes, for output j</th><th class="num">Loop iterations</th><th>Reads → writes</th><th>Runs per block step</th></tr></thead>
<tbody><tr class="section"><td colspan="5"><code>gru</code> 4×4: three kernels, with the custom ops <code>act16</code> (σ, tanh) and <code>rsat16</code> (round, shift, saturate)</td></tr>
{''.join(kt.split('</tr>')[i] + '</tr>' for i in range(3))}
<tr class="section"><td colspan="5">HyCUBE 4×4 and 8×8: five micro-kernels, plain ALU operations only (σ is built from tanh)</td></tr>
{''.join(kt.split('</tr>')[i] + '</tr>' for i in range(3, 8))}
</tbody></table>
<p class="caption2 small">Iterations: the MAC loop runs k = 0 … {GP.MAC_ITERS - 1}, input i = k mod {GP.B} and column j = k / {GP.B}, with one dummy column; the gate loops run one dummy iteration and {GP.B} outputs. Every kernel starts with a dummy iteration because CGRA-ME has no trip count and its pipeline fill repeats the first iteration (Step 0).</p>''',
                   ['cgra/kernels/', 'cgra/schedule.py', 'params/gru_params.yaml', 'rtl/generated/<arch>/manifest.json']))

  # step 3: the two 4x4 architectures side by side
  S.append(slide('Step 3 · Architectures', 'HyCUBE 4×4 vs <code>gru</code> 4×4: same size, different PEs', arch_compare_body(m),
                   ['cgra/archs/GruArch.cpp', 'rtl/generated/<arch>/manifest.json']))

  # the kernel's dataflow
  S.append(slide('Step 3 · Dataflow', 'Inside one block step: how the dependencies flow', f'''
{dataflow_html()}
<p class="caption2 small">Names as in the C kernels and the next slides: S<sub>g</sub> are the running sums, pre<sub>g</sub> is the pre-activation g = x·W + b in Q4.11 (the update gate's −1 is folded into b<sub>u</sub>, so u = σ(pre<sub>u</sub>) is σ(g<sub>u</sub> − 1)), rc = r·pre<sub>c</sub> rounded by 2<sup>15</sup>, c = tanh(rc), h′ the new state. Every pre<sub>g</sub> needs all 64 products of its column, so the multiply-accumulate finishes before any gate starts; r comes before c, u is independent of r and c, and the blend needs c, u and the old h. Under each operation: the kernel that computes it on HyCUBE and on <code>gru</code> (without the <code>gru_</code> prefix).</p>''',
                   ['docs/RSSM_team_plan.md §2', 'rtl/generated/<arch>/manifest.json']))

  # step 3: each kernel's placement as a flow, with what every op computes
  P = m['place']
  def at(arch, kernel, label):  # noqa: E306  the cell an op with this label runs on
    lab = FLOW_LABELS[(arch, kernel)]
    op = next(o for o, (_, l, _) in lab.items() if l == label)
    return short_cell(P[arch][kernel]['ops'][op][0])
  def on_mul(arch, kernel):  # noqa: E306
    lab = FLOW_LABELS[(arch, kernel)]
    return [lab[o][1] for o, (_, _, u, _) in P[arch][kernel]['ops'].items() if u == 'MUL']
  gm, gr, gh, m1 = P['gru4']['gru_mac'], P['gru4']['gru_gate_r_x'], P['gru4']['gru_gate_h_x'], P['hycube4']['gru_mac1']
  mul_cols = sorted({at('gru4', 'gru_mac', f'x·W_{g}')[1] for g in 'rcu'})
  S.append(flow_slide(m, 'gru4', 'gru_mac', '<code>gru_mac</code> on <code>gru</code> 4×4: x·W for all three gates', [
      f"x[i] is loaded once ({at('gru4', 'gru_mac', 'x[i]')}) and used by all three gates; each gate's W[i][j] comes from a right-side port, so data enters from both edges.",
      f"Each x·W and its running-sum add share a PE, so the sum stays in that PE's register. The data multiplies run in columns {', '.join(mul_cols)}; the MAC PEs' multipliers only carry address arithmetic ({', '.join(fmt_label(x) for x in on_mul('gru4', 'gru_mac'))}).",
      f"A new iteration starts every II = {gm['ii']} cycles and the contexts repeat with it, so a value made in context 1 is used in context 0 of the next round.",
  ], ['results/step3/placement.json', 'cgra/kernels/gru_mac/gru_mac.c']))
  S.append(flow_slide(m, 'gru4', 'gru_gate_r_x', '<code>gru_gate_r</code> on <code>gru</code> 4×4: from the sums to r and rc', [
      "Output j's dot product is the difference of two consecutive running sums from <code>gru_mac</code>; adding the bias (b·2<sup>11</sup>) and rounding by 2<sup>13</sup> gives the Q4.11 pre-activation, one <code>rsat16</code> on an ACT PE.",
      "σ(pre<sub>r</sub>) is one <code>act16</code>; r·pre<sub>c</sub> is rounded and saturated by a third <code>rsat16</code> and stored as rc for <code>gru_gate_h</code>.",
      f"Per output: {gr['summary']['mem_ports_used']} memory ports busy at II {gr['ii']}; the r and c paths run side by side until the multiply.",
  ], ['results/step3/placement.json', 'cgra/kernels/gru_gate_r/gru_gate_r.c']))
  S.append(flow_slide(m, 'gru4', 'gru_gate_h_x', '<code>gru_gate_h</code> on <code>gru</code> 4×4: u, c and the new h', [
      "u (from the sums and bias) and c = tanh(rc) (from the stored rc) are independent paths that meet in the blend.",
      "The blend is one multiply: h + u·(c − h), rounded (+ 2<sup>14</sup>, then / 2<sup>15</sup>) and saturated by <code>rsat16</code>.",
      f"h is read ({at('gru4', 'gru_gate_h_x', 'h[j] (old)')}) and written back ({at('gru4', 'gru_gate_h_x', 'h[j] ← h′')}) at the same address: the state is updated in place for the next step.",
  ], ['results/step3/placement.json', 'cgra/kernels/gru_gate_h/gru_gate_h.c']))
  S.append(flow_slide(m, 'hycube4', 'gru_mac1', '<code>gru_mac1</code> on HyCUBE 4×4: one gate\'s x·W per run', [
      f"One gate per run: the kernel runs {runs['hycube4']['gru_mac1']} times per block step; its IO inputs w_base and s_base select the gate's W columns and sums.",
      f"II {m1['ii']}: one iteration per cycle, but one gate per iteration, so {runs['hycube4']['gru_mac1']} × {GP.MAC_ITERS:,} × {m1['ii']} = {runs['hycube4']['gru_mac1'] * GP.MAC_ITERS * m1['ii']:,} cycles of iterations, against {GP.MAC_ITERS:,} × {gm['ii']} = {GP.MAC_ITERS * gm['ii']:,} for <code>gru_mac</code>'s three gates on <code>gru</code>.",
      f"All memory traffic goes through the left column: x[i] ({at('hycube4', 'gru_mac1', 'x[i]')}), W ({at('hycube4', 'gru_mac1', 'W_g[i][j]')}) and the store ({at('hycube4', 'gru_mac1', 'S_g[j] ← S_g')}).",
  ], ['results/step3/placement.json', 'cgra/kernels/gru_mac1/gru_mac1.c']))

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
<li><code>make reproduce-fast</code>: setup check, then <code>verify-step0</code> … <code>verify-step5</code> and <code>verify-step7</code> from committed inputs, {d['rep']['total_wall_s']:,} s; <code>make verify-step6</code> runs it in a fresh clone.</li>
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
.fgrid { display:grid; }
.fcell { border-radius:6px; font-size:10.5px; line-height:1.28; display:flex; flex-direction:column; justify-content:center;
  align-items:center; text-align:center; padding:2px 4px; overflow:hidden; }
.fcell.pe { border:1px solid var(--axis); } .fcell.mac { background:var(--mac); } .fcell.act { background:var(--act); }
.fcell.mem { background:var(--chip); font-size:10px; } .fcell.io { border:1px solid var(--grid); font-size:9.5px; }
.fcell.idle { opacity:.4; } .fcell.corner { visibility:hidden; }
.fcell .dat { color:var(--ink); font-weight:600; } .fcell .adr { color:var(--muted); }
.fcell i { font-style:normal; font-weight:400; color:var(--muted); margin-right:3px; }
.fcell .mulu { text-decoration:underline; text-underline-offset:2px; }
.fcell sub, .fcell sup { font-size:.75em; }
ul.paths { list-style:none; padding:0; margin:0 0 12px; font-size:13.5px; line-height:1.45; } ul.paths li { margin-bottom:7px; }
table.kernels { font-size:13.5px; } table.kernels td { padding:5px 12px 5px 0; vertical-align:top; }
table.kernels tr.section td { font-weight:600; color:var(--accent); font-size:13px; padding-top:8px; border-bottom:1px solid var(--axis); }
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


def render_deck(sections, title, generator, extra_css=''):
  """The self-contained HTML page around a list of <section class="slide"> strings."""
  body = '\n'.join(sections)
  return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title, quote=False)}</title>
<!-- Generated by {generator} from results/ (do not edit; run: make slides). -->
<style>{CSS}{extra_css}</style>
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


def render(d):
  return render_deck(slides(d), "world-model-cgra: DreamerV3's GRU step on CGRAs", 'scripts/make_slides.py')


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
