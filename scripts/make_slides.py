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


def cycles_chart(d):
  """Horizontal stacked bars: configuration loads, kernel runs, controller overhead per block step."""
  series = [('Configuration loads (scan chain)', 'config_cycles', 's1'), ('Kernel runs', 'kernel_cycles_tb', 's2'),
            ('Controller overhead', 'run_overhead', 's3')]
  W, left, right, top, row_h, bar_h = 760, 112, 84, 14, 52, 24
  plot_w, xmax, ticks = W - left - right, 70000, [0, 20000, 40000, 60000]
  H = top + row_h * len(ARCHS) + 34
  out = [f'<svg class="chart" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
         'aria-label="Cycles per block step by array, split into configuration loads, kernel runs and controller overhead">']
  for t in ticks:
    x = left + plot_w * t / xmax
    out.append(f'<line class="grid" x1="{x:.1f}" y1="{top - 6}" x2="{x:.1f}" y2="{top + row_h * len(ARCHS)}"/>')
    out.append(f'<text class="tick" x="{x:.1f}" y="{top + row_h * len(ARCHS) + 18}" text-anchor="middle">'
               f'{"0" if t == 0 else f"{t // 1000}K"}</text>')
  for i, a in enumerate(ARCHS):
    c = d['cyc'][a]
    total = int(c['rtl_start_to_done'])
    vals = [int(c[k]) for _, k, _ in series]
    assert sum(vals) == total and int(c['residual']) == 0, f'{a}: breakdown does not add up'
    y = top + i * row_h + (row_h - bar_h) / 2
    out.append(f'<text class="rowlabel" x="{left - 12}" y="{y + bar_h / 2 + 5:.1f}" text-anchor="end">{NAME[a]}</text>')
    x = left
    for j, ((name, _, cls), v) in enumerate(zip(series, vals)):
      w = plot_w * v / xmax
      last = j == len(series) - 1
      dw = w if last else max(w - 2, 0.5)  # 2px surface gap between touching segments
      tip = e(f'{NAME[a]} · {name}: {v:,} cycles ({100 * v / total:.1f}%)')
      if last:  # 4px rounded data end
        r = min(4, dw / 2)
        path = (f'M{x:.2f},{y:.2f} h{dw - r:.2f} a{r:.2f},{r:.2f} 0 0 1 {r:.2f},{r:.2f} v{bar_h - 2 * r:.2f} '
                f'a{r:.2f},{r:.2f} 0 0 1 {-r:.2f},{r:.2f} h{-(dw - r):.2f} z')
        out.append(f'<path class="seg {cls}" d="{path}"/>')
      else:
        out.append(f'<rect class="seg {cls}" x="{x:.2f}" y="{y:.2f}" width="{dw:.2f}" height="{bar_h}"/>')
      hx, hw = (x + w / 2 - 7, 14) if w < 14 else (x, w)  # hit target at least 14px wide
      out.append(f'<rect class="hit" x="{hx:.2f}" y="{y - 4:.2f}" width="{hw:.2f}" height="{bar_h + 8}" '
                 f'tabindex="0" data-tip="{tip}"><title>{tip}</title></rect>')
      x += w
    out.append(f'<text class="total" x="{x + 8:.1f}" y="{y + bar_h / 2 + 5:.1f}">{total:,}</text>')
  out.append('</svg>')
  legend = ''.join(f'<span class="key"><i class="sw {cls}"></i>{name}</span>' for name, _, cls in series)
  rows = ''.join(
      f'<tr><td>{NAME[a]}</td>' + ''.join(f'<td class="num">{n(d["cyc"][a][k])}</td>' for _, k, _ in series)
      + f'<td class="num"><b>{n(d["cyc"][a]["rtl_start_to_done"])}</b></td>'
      f'<td class="num">{100 * float(d["cyc"][a]["config_share"]):.1f}%</td></tr>' for a in ARCHS)
  table = ('<table class="data compact"><thead><tr><th>Array</th><th class="num">Config loads</th><th class="num">Kernel runs</th>'
           '<th class="num">Overhead</th><th class="num">Start to done</th><th class="num">Config share</th></tr></thead>'
           f'<tbody>{rows}</tbody></table>')
  return f'<div class="legend">{legend}</div>{"".join(out)}{table}'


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
  return m


def slides(d):
  m = metrics(d)
  (cyc, syn, man, host, area, path, speed, axc, axt, h8, bound, share, agree, base, acc, tg, num, reg8, words, vs, nat,
   smoke_runs, smoke_ok, prot_checks, gru_maps, v) = (
      m[k] for k in ('cyc', 'syn', 'man', 'host', 'area', 'path', 'speed', 'axc', 'axt', 'h8', 'bound', 'share', 'agree',
                     'base', 'acc', 'tg', 'num', 'reg8', 'words', 'vs', 'nat', 'smoke_runs', 'smoke_ok', 'prot_checks',
                     'gru_maps', 'v'))
  S = []

  # 1. title
  S.append(f'''<section class="slide title" aria-label="Title">
<div class="kicker">EECS 573 · world-model-cgra</div>
<h1 class="big">Accelerating DreamerV3's recurrent world-model step on CGRAs</h1>
<p class="sub">A generic CGRA (CGRA-ME's HyCUBE) against one specialized for the workload (<code>gru</code>), from the trained model down to bit-exact RTL.</p>
<div class="tiles three">
{tile('Bit-exact RTL on 3 arrays', f'{words:,}', f'h words per array, all 8 blocks, 0 mismatches')}
{tile('Specialized vs generic 4×4', f'{speed:.2f}× fewer', 'cycles per block step, with host transfers')}
{tile('Where the generic cycles go', f'{share["hycube4"]:.0f}%', 'of a HyCUBE 4×4 block step is configuration loading')}
</div>
<div class="foot"><span>Sources: {foot('results/step5/regression_8blocks_<arch>.json', 'results/step5/cycles.csv', 'results/step5/synth.json')}</span><span class="pageno"></span></div>
</section>''')

  # 2. the kernel
  S.append(slide('The workload', 'One GRU block step of the RSSM sequence model', f'''
<div class="cols">
<ul>
<li>DreamerV3's world model runs this step for every observed and every imagined time step (15-step imagination rollouts train the actor and critic).</li>
<li>The deterministic state h is split into <b>8 independent blocks of 64</b>; each block has its own weights W<sub>k</sub> (64×192), resident during a rollout.</li>
<li>Forward inference only: no backprop, weights fixed, h loop-carried and kept on-chip.</li>
<li>Fixed point: int16 values, 32-bit accumulators, piecewise-linear tanh and sigmoid.</li>
</ul>
<div class="flowv">
<div class="box"><b>x<sub>k</sub></b> (64, from the host layers) and <b>h<sub>k</sub></b> (64)</div><div class="down">↓</div>
<div class="box">g = x<sub>k</sub>·W<sub>k</sub> + b<sub>k</sub> <span class="muted">— 64×192 multiply-accumulate</span></div><div class="down">↓</div>
<div class="box">r = σ(g<sub>r</sub>) · c = tanh(r ⊙ g<sub>c</sub>) · u = σ(g<sub>u</sub> − 1)</div><div class="down">↓</div>
<div class="box">h<sub>k</sub> ← h<sub>k</sub> + u ⊙ (c − h<sub>k</sub>) <span class="muted">— one multiply</span></div>
</div>
</div>''', ['docs/RSSM_team_plan.md §2–3']))

  # 3. plan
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

  # 4. step 0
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

  # 5. step 1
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

  # 6. step 2
  S.append(slide('Step 2 · Workload', 'A trained agent, real vectors, and the cost of fixed point', f'''
<div class="tiles three">
{tile('One step, fixed vs float', f"{acc['one_step']:.5f}", f"max error over {acc['one_step_steps']} steps; target ≤ 2⁻⁹ = {tg['one_step']:.5f}")}
{tile('15-step closed loop, median', f"{acc['rollout_median']:.5f}", f"over {acc['rollout_files']} rollouts; target ≤ 2⁻⁶ = {tg['rollout_median']:.4f}")}
{tile('15-step closed loop, worst', f"{acc['rollout_max']:.4f}", f"target ≤ 2⁻⁵ = {tg['rollout_every']:.4f}")}
</div>
<ul class="spaced">
<li>DreamerV3 trained on walker-walk: {d['train']['episodes']} episodes, mean return {d['train']['first']} → {d['train']['last']} (first vs last 10); checkpoint at env step {n(d['train']['ckpt'])}.</li>
<li>{vs['imagine']['files'] + vs['observe']['files'] + vs['directed']['files']} vector files: {vs['imagine']['files']} imagination rollouts, {vs['observe']['files']} observed steps, {vs['directed']['files']} directed edge cases (saturation, extremes).</li>
<li>Baseline for one block step at batch 1: {base[('cpu', 'block', 1)]:.2f} µs on a server CPU, {base[('cuda', 'block', 1)]:.1f} µs on an H100.</li>
</ul>''', ['results/step2/accuracy.json', 'results/step2/train_curve.md', 'results/step2/vector_set.json', 'results/step2/baseline.json']))

  # 7. step 3: kernels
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

  # 8. step 3: the specialized array
  grid = []
  for row in range(4):
    grid.append('<div class="mp">mem</div>')
    for col in range(4):
      kind = 'mac' if col == 0 else 'act' if col == 3 else 'pe'
      grid.append(f'<div class="pe {kind}">{ {"mac": "MAC", "act": "ACT", "pe": "PE"}[kind] }</div>')
    grid.append('<div class="mp">mem</div>')
  S.append(slide('Step 3 · Specialized architecture', '<code>gru</code>: HyCUBE plus what this kernel needs', f'''
<div class="cols">
<div class="arraywrap"><div class="array">{''.join(grid)}</div>
<div class="caption">gru 4×4: HyCUBE's PEs and crossbar interconnect, built from CGRA-ME's own modules</div></div>
<ul>
<li><b>MAC PEs</b> (left column): a multiplier feeds the ALU, so one PE computes s + x·w per cycle.</li>
<li><b>ACT PEs</b> (right column): custom ops <code>act16</code> (tanh or sigmoid with the table in a ROM) and <code>rsat16</code> (round, shift, saturate).</li>
<li><b>Memory ports on both sides of every row:</b> 8, against HyCUBE's 4.</li>
<li>So the step needs {len(man['gru4']['runs'])} kernel runs instead of {len(man['hycube4']['runs'])}, and fewer configuration loads.</li>
</ul>
</div>''', ['cgra/archs/GruArch.cpp', 'cgra/ops/gen_ops.py', 'rtl/generated/<arch>/manifest.json']))

  # 9. step 4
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

  # 10. step 5: verification and cycles
  reg = d['reg']
  S.append(slide('Step 5 · Verification', 'Bit-exact everywhere; configuration dominates', f'''
<div class="cols wide-left">
<div>{cycles_chart(d)}</div>
<ul class="small">
<li><b>Regression:</b> every vector file runs as a closed-loop rollout on every array: {reg['gru4']['files']} files, {reg['gru4']['steps']} steps; with all 8 blocks, {words:,} h words per array, 0 mismatches.</li>
<li>Every RTL cycle is accounted for: configuration + kernels + overhead.</li>
<li>The Step 3 analytical model is within {min(agree):.1f}–{max(agree):.1f}%.</li>
</ul>
</div>''', ['results/step5/regression.json', 'results/step5/regression_8blocks_<arch>.json', 'results/step5/cycles.csv']))

  # 11. step 5: comparison
  S.append(slide('Step 5 · Evaluation', 'Specialization pays, in cycles and in area × time', f'''
<div class="tiles four">
{tile('Cycles per block step', f'{speed:.2f}× fewer', f"gru 4×4: {host['gru4']:,} vs HyCUBE 4×4: {host['hycube4']:,} (with host)")}
{tile('Logic area (Nangate45)', f"{area['gru4']:,.0f} µm²", f"vs {area['hycube4']:,.0f} µm² for HyCUBE 4×4")}
{tile('Area × cycles', f'{axc:.2f}', 'relative to HyCUBE 4×4 (lower is better)')}
{tile('Area × time', f'{axt:.2f}', f"slowest PE path {path['gru4']:.0f} ps vs {path['hycube4']:.0f} ps")}
</div>
<ul class="spaced">
<li><b>Bigger generic array is slower:</b> HyCUBE 8×8 runs at {h8:.2f}× the 4×4's speed; its longer bitstreams cost more than its lower IIs save.</li>
<li><b>Against a CPU and a GPU</b> (float32, batch 1): one array at its clock bound needs ≥ {bound['gru4']:.1f} µs per block step, against {base[('cpu', 'block', 1)]:.2f} µs (CPU) and {base[('cuda', 'block', 1)]:.1f} µs (H100). The CGRA's case rests on area and energy; energy was not measured.</li>
</ul>''', ['results/step5/cycles.csv', 'results/step5/synth.json', 'results/step2/baseline.json']))

  # 12. step 6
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

  # 13. takeaways
  S.append(slide('Takeaways', 'What we learned, and what would come next', f'''
<div class="cols">
<div>
<div class="subhead">Results</div>
<ul class="small">
<li>A workload-specialized CGRA beats a generic one of the same size: {speed:.2f}× fewer cycles, {axc:.2f} area × cycles.</li>
<li>CGRA-ME's 1-bit scan chain dominates: {share['hycube4']:.1f}% (HyCUBE 4×4), {share['hycube8']:.1f}% (8×8), {share['gru4']:.1f}% (gru) of a block step.</li>
<li>Bit-exact from the trained model's data to the generated RTL on all three arrays.</li>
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
</div>''', ['results/step5/cycles.csv', 'results/step5/synth.json', 'docs/WRITEUP.md']))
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
.arraywrap { display:flex; flex-direction:column; align-items:center; }
.array { display:grid; grid-template-columns:30px repeat(4, 74px) 30px; grid-auto-rows:74px; gap:8px; }
.pe { border-radius:8px; display:grid; place-items:center; font-weight:600; font-size:15px; border:1px solid var(--axis); }
.pe.mac { background:var(--mac); } .pe.act { background:var(--act); }
.mp { border-radius:6px; background:var(--chip); display:grid; place-items:center; font-size:11px; color:var(--ink2);
  writing-mode:vertical-rl; }
.caption { font-size:14px; color:var(--muted); margin-top:14px; text-align:center; max-width:420px; }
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
