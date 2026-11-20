"""Write docs/checkin_slides.html: a short deck for a 10-minute project check-in with the professor.

Usage (repo root): python3 scripts/make_checkin_slides.py [--check]
Nine slides: DreamerV3, the RSSM step, goal and approach, why the sequence model's GRU, the kernels
mapped to the GRU step, HyCUBE vs gru, preliminary results, limits and next steps. It reuses the
team deck's builders (scripts/make_slides.py); every number is read from the committed results/
files, rtl/generated/<arch>/manifest.json or params/size1m_core_params.npz, and each slide's footer
names its sources. --check exits 1 if docs/checkin_slides.html is not what they produce.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_slides import (ARCHS, NAME, REPO, arch_compare_body, dataflow_html, e, load, metrics,  # noqa: E402
                         plan_cards, render_deck, schedule_text, slide, tile, timeline_svg)

OUT = REPO / 'docs' / 'checkin_slides.html'
PAPER = 'Hafner et al., DreamerV3 (2023)'


def diagram(nodes, edges, labels, W, H, mid):
  """Boxes and arrows: nodes (x, y, w, h, main, detail, extra class), edges as polylines, edge labels."""
  lines = ''.join(f'<polyline class="edge" points="{" ".join(f"{x},{y}" for x, y in pts)}" marker-end="url(#{mid})"/>'
                  for pts in edges)
  svg = (f'<svg class="dfedges" viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true"><defs>'
         f'<marker id="{mid}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">'
         f'<path class="ahead" d="M0,0 L8,4 L0,8 z"/></marker></defs>{lines}</svg>')
  boxes = ''.join(f'<div class="dfnode {cls}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px">'
                  f'<div class="main">{main}</div>' + (f'<div class="det">{det}</div>' if det else '') + '</div>'
                  for x, y, w, h, main, det, cls in nodes)
  labs = ''.join(f'<div class="dflabel" style="left:{x}px;top:{y}px">{t}</div>' for t, x, y in labels)
  return f'<div class="dfg" style="width:{W}px;height:{H}px">{svg}{boxes}{labs}</div>'


def dreamer_loop():
  nodes = [
      (0, 66, 160, 92, 'Environment', 'walker-walk (DeepMind Control)', 'in'),
      (224, 66, 170, 92, 'Replay buffer', 'sequences of observations, actions and rewards', ''),
      (458, 58, 210, 108, 'World model (RSSM)', 'learns to predict the next state, the reward and whether the episode continues', 'hl'),
      (732, 66, 186, 92, 'Imagination', '15-step rollouts in the model, from every replayed state', ''),
      (982, 66, 154, 92, 'Actor and critic', 'learn from the imagined trajectories', ''),
  ]
  edges = [[(160, 112), (224, 112)], [(394, 112), (458, 112)], [(668, 112), (732, 112)], [(918, 112), (982, 112)],
           [(1059, 158), (1059, 196), (80, 196), (80, 158)]]
  labels = [('data', 192, 106), ('train', 426, 106), ('roll out', 700, 106), ('learn', 950, 106),
            ('acting: the actor picks each action from the world model\'s current state', 572, 192)]
  return diagram(nodes, edges, labels, 1136, 206, 'ah-dv')


def rssm_step():
  sub = lambda s, i: f'{s}<sub>{i}</sub>'  # noqa: E731
  h0, z0, a0, ht, zt, xt = sub('h', 't−1'), sub('z', 't−1'), sub('a', 't−1'), sub('h', 't'), sub('z', 't'), sub('x', 't')
  nodes = [
      (0, 138, 150, 70, f'{h0}, {z0}, {a0}', 'the last state and action', 'in'),
      (190, 112, 250, 122, 'Sequence model', f'{ht} = f({h0}, {z0}, {a0}): input layers, then a block GRU. Runs on every step.', 'hl'),
      (534, 0, 200, 34, f'{xt} (observation)', '', 'in'),
      (504, 52, 260, 104, 'Encoder (posterior)', f'{zt} ~ q({zt} | {ht}, {xt}): only when there is a real observation', ''),
      (504, 196, 260, 104, 'Dynamics predictor (prior)', f'ẑ<sub>t</sub> ~ p(ẑ<sub>t</sub> | {ht}): predicts z without an observation; used in imagination', ''),
      (836, 118, 300, 110, f'Model state s<sub>t</sub> = ({ht}, {zt})', 'read by the reward, continue and decoder heads, and by the actor and critic', ''),
  ]
  edges = [[(150, 173), (190, 173)], [(634, 34), (634, 52)],
           [(440, 150), (472, 150), (472, 104), (504, 104)], [(440, 196), (472, 196), (472, 248), (504, 248)],
           [(440, 173), (836, 173)],
           [(764, 104), (800, 104), (800, 156), (836, 156)], [(764, 248), (800, 248), (800, 192), (836, 192)],
           [(986, 228), (986, 318), (75, 318), (75, 208)]]
  labels = [(ht, 640, 169), (zt, 818, 100), ('ẑ<sub>t</sub>', 818, 244), ('next step', 530, 314)]
  return diagram(nodes, edges, labels, 1136, 326, 'ah-rssm')


def mac_chart():
  """Multiply-adds per step in the sequence model, from the trained parameters' shapes."""
  p = np.load(REPO / 'params' / 'size1m_core_params.npz')
  macs = lambda k: int(np.prod(p[k].shape))  # noqa: E731  one multiply-add per weight per step
  rows = [('Input layers (dynin0–2)', sum(macs(f'dynin{i}/kernel') for i in range(3)), 'mixes all 8 blocks', False),
          ('Block layer (dynhid0)', macs('dynhid0/kernel'), 'then RMSNorm across all 8 blocks', False),
          ('Block GRU (dyngru)', macs('dyngru/kernel'), 'our kernel: 8 blocks of 64 × 192', True)]
  total = sum(v for _, v, _, _ in rows)
  W, left, right, row_h, bar_h, top = 540, 0, 96, 64, 18, 4
  plot_w, vmax = W - left - right, max(v for _, v, _, _ in rows)
  out = [f'<svg class="chart" viewBox="0 0 {W} {top + row_h * len(rows)}" width="{W}" height="{top + row_h * len(rows)}" '
         'role="img" aria-label="Multiply-adds per step in the sequence model">']
  for i, (name, v, note, hl) in enumerate(rows):
    y = top + i * row_h
    w = plot_w * v / vmax
    tip = e(f'{name}: {v:,} multiply-adds per step ({100 * v / total:.0f}%)')
    out.append(f'<text class="rowlabel left" x="{left}" y="{y + 13}"><tspan class="{"strong" if hl else ""}">{e(name)}</tspan>'
               f'<tspan class="note"> {e(note)}</tspan></text>')
    r = min(4, w / 2)
    out.append(f'<path class="bar {"hl" if hl else "mute"}" d="M{left},{y + 22} h{w - r:.1f} a{r},{r} 0 0 1 {r},{r} '
               f'v{bar_h - 2 * r} a{r},{r} 0 0 1 {-r},{r} h{-(w - r):.1f} z"/>')
    out.append(f'<rect class="hit" x="{left}" y="{y + 18}" width="{w:.1f}" height="{bar_h + 8}" tabindex="0" data-tip="{tip}">'
               f'<title>{tip}</title></rect>')
    out.append(f'<text class="total" x="{left + w + 8:.1f}" y="{y + 22 + bar_h - 4}">{v:,}</text>')
  out.append('</svg>')
  return ''.join(out), rows, total


def deck(d):
  m = metrics(d)
  cyc, man, host, area, path, F, base = m['cyc'], m['man'], m['host'], m['area'], m['path'], m['facts'], m['base']
  vs = m['vs']
  sh = {(r['arch'], r['kernel']): r['kernel_cycles'] for r in d['shared']['rows']}
  S = []

  # title
  S.append('''<section class="slide title" aria-label="Title">
<div class="kicker">EECS 573 · project check-in</div>
<h1 class="big">Accelerating DreamerV3's world-model step on CGRAs</h1>
<p class="sub">A generic CGRA (CGRA-ME's HyCUBE) against one we specialized for the GRU step (<code>gru</code>), from a trained agent down to bit-exact RTL.</p>
<p class="status"><b>Status:</b> all seven steps are done and reproducible from the repo; the results here are preliminary.</p>
<div class="foot"><span></span><span class="pageno"></span></div>
</section>''')

  # 1. DreamerV3
  S.append(slide('Background', 'DreamerV3: learning inside a world model', f'''
{dreamer_loop()}
<div class="cols wide-right">
<ul class="small">
<li><b>World model:</b> learned from replayed experience; it predicts how the state evolves, the reward and whether the episode continues.</li>
<li><b>Imagination:</b> from every replayed state ({16 * 64:,} starts), the world model rolls forward 15 steps without the environment; the actor and critic learn from those trajectories.</li>
<li><b>Acting:</b> each real step, the world model updates its state from the observation and the actor picks the action.</li>
</ul>
{tile('Our trained agent (walker-walk, size1m preset)', f"{d['train']['first']} → {d['train']['last']}", f"mean episode return, first vs last 10 episodes; checkpoint at env step {n_(d['train']['ckpt'])}")}
</div>''', [PAPER, 'docs/RSSM_team_plan.md §2', 'results/step2/train_curve.md']))

  # 2. the RSSM step
  S.append(slide('Background', 'One RSSM step, in three parts', f'''
{rssm_step()}
<div class="sizes">
<div><b>h</b>: 512 numbers in 8 blocks of 64, deterministic and carried from step to step</div>
<div><b>z</b>: 32 categorical variables × 4 classes, stochastic</div>
<div><b>a</b>: 6 values for walker-walk</div>
</div>''', [PAPER, 'docs/RSSM_team_plan.md §1', 'third_party/dreamerv3/dreamerv3/configs.yaml (size1m)']))

  # 3. goal and approach
  S.append(slide('Our project', 'Goal and approach', f'''
<p class="lead">Run the GRU step of DreamerV3's sequence model on a CGRA, and compare a generic array (CGRA-ME's HyCUBE, 4×4 and 8×8) with a 4×4 array we specialized for it (<code>gru</code>). Every result is checked bit for bit against a fixed-point golden model fed real data from the trained agent.</p>
<div class="steps">{plan_cards()}</div>
<ul class="spaced small">
<li><b>Flow:</b> trained agent → fixed-point golden model → C kernels → CGRA-ME mapping → RTL around CGRA-ME's generated array → regression, cycle counts and synthesis.</li>
<li><b>Status:</b> all seven steps are done. One command (<code>make reproduce-fast</code>) re-runs every check from the committed inputs.</li>
</ul>''', ['docs/RSSM_team_plan.md §6', 'docs/WRITEUP.md']))

  # 4. why the sequence model's GRU
  chart, rows, total = mac_chart()
  gru_macs = rows[2][1]
  S.append(slide('Our project', 'Why the sequence model, and its GRU', f'''
<div class="cols">
<ul class="small">
<li><b>On every path:</b> the sequence model runs on every observed and every imagined step; the encoder and the dynamics predictor each run on only one of them.</li>
<li><b>Recurrent:</b> h<sub>t</sub> needs h<sub>t−1</sub>, so steps cannot overlap in time; the step's latency is the rollout's critical path.</li>
<li><b>Fits a CGRA:</b> the GRU is block-diagonal, 8 independent blocks of 64. Each block's 12,288 weights (24 KB at 16 bits) stay resident, and its h stays on-chip.</li>
<li><b>Custom ops:</b> the gating (σ, tanh, the blend) is a small fixed dataflow graph, where specialized function units help.</li>
<li><b>Inference only:</b> imagination is forward-only, and the weights are fixed during a rollout.</li>
</ul>
<div>
<div class="subhead">Multiply-adds per step in the sequence model (size1m)</div>
{chart}
<p class="caption2 small">The block GRU is {100 * gru_macs / total:.0f}% of the sequence model's {total:,} multiply-adds. The block layer does more, but its RMSNorm reduces across all 8 blocks, so it is not block-local; moving it onto the array is a stretch goal.</p>
</div>
</div>''', ['docs/RSSM_team_plan.md §1–2', 'params/size1m_core_params.npz']))

  # 5. kernels mapped to the GRU step
  S.append(slide('Implementation', 'The GRU step as kernels on each array', f'''
{dataflow_html()}
<p class="caption2 small">Under each operation, the kernel that computes it. <b>HyCUBE</b>: {', '.join(schedule_text(man['hycube4']).split(' · '))}; {F['hycube4']['runs']} runs per block step, all plain ALU operations. <b><code>gru</code></b>: {schedule_text(man['gru4'])}; {F['gru4']['runs']} runs, with custom ops <code>act16</code> (σ, tanh) and <code>rsat16</code> (round, shift, saturate).</p>''',
                   ['cgra/kernels/', 'rtl/generated/<arch>/manifest.json']))

  # 6. the two arrays
  S.append(slide('Implementation', 'HyCUBE 4×4 vs <code>gru</code> 4×4: same size, different PEs', arch_compare_body(m),
                 ['cgra/archs/GruArch.cpp', 'rtl/generated/<arch>/manifest.json']))

  # 7. preliminary results
  share = m['share']
  cfg_note = "of each array's cycles: the 1-bit scan chain"
  S.append(slide('Preliminary results', 'Bit-exact, and 2.5× fewer cycles on <code>gru</code>', f'''
<div class="tiles four">
{tile('Bit-exact on all 3 arrays', f"{m['words']:,}", 'h words per array, all 8 blocks, 0 mismatches against the golden model')}
{tile('gru 4×4 vs HyCUBE 4×4', f"{m['speed']:.2f}× fewer", f"cycles per block step: {host['gru4']:,} vs {host['hycube4']:,}")}
{tile('Logic area', f"{area['gru4']:,.0f} µm²", f"vs {area['hycube4']:,.0f} µm²; area × time {m['axt']:.2f} at the slowest paths ({path['gru4']:.0f} vs {path['hycube4']:.0f} ps)")}
{tile('Configuration loading', f"{min(share.values()):.0f}–{max(share.values()):.0f}%", cfg_note)}
</div>
<div class="subhead spacedtop">Where the cycles of one block step go</div>
{timeline_svg(m)}''', ['results/step5/regression_8blocks_<arch>.json', 'results/step5/cycles.csv', 'results/step5/synth.json']))

  # 8. limits and next steps
  cfg = F['gru4']['chain']
  gate = [(k, sh[('gru4', k)]) for k in ('gru_gate_r_x', 'gru_gate_h_x')]
  free = (host['gru4'] - int(cyc['gru4']['config_cycles'])) * path['gru4'] * 1e-6
  S.append(slide('Discussion', 'What limits us, and what we would do next', f'''
<div class="cols">
<div>
<div class="subhead">What limits us</div>
<ul class="small">
<li><b>Configuration loading:</b> every kernel change shifts a {cfg:,}-bit bitstream in, one bit per cycle. The gate kernels run for {gate[0][1]} and {gate[1][1]} cycles after it, so they spend about {100 * cfg / (cfg + max(g for _, g in gate)):.0f}% of their time loading.</li>
<li><b>MAC PEs under-used:</b> ClusteredMapper puts the x·W multiplies on plain ALUs; the MAC PEs only carry address arithmetic.</li>
<li><b>Against a CPU</b> (float32, batch 1): one <code>gru</code> array needs at least {m['bound']['gru4']:.1f} µs per block step at its clock bound, or {free:.0f} µs if configuration were free, against {base[('cpu', 'block', 1)]:.2f} µs on the server CPU.</li>
</ul>
</div>
<div>
<div class="subhead">Next steps (feedback on priorities welcome)</div>
<ul class="small">
<li>A wider or double-buffered configuration port, so the next kernel loads while the current one runs.</li>
<li>Run each kernel over all 8 blocks before switching, to amortize each load 8 times.</li>
<li>MAC-aware mapping, unrolling across columns, or hardware address generation, for more multiply-adds per cycle.</li>
<li>Place and route with real SRAM, for the clock period and energy, where a CGRA could compete.</li>
</ul>
</div>
</div>''', ['results/step5/cycles.csv', 'results/step4/shared_array.json', 'results/step3/placement.json', 'results/step2/baseline.json']))
  return S


def n_(v):
  return f'{int(float(v)):,}'


EXTRA_CSS = """
.dfnode.hl { border:2px solid var(--accent); }
.subhead.spacedtop { margin-top:22px; }
.dfnode .det { font-size:12.5px; }
.status { font-size:19px; color:var(--ink2); margin:0; }
.lead { font-size:19px; line-height:1.45; margin:0 0 22px; max-width:1100px; }
.cols.wide-right { grid-template-columns:1.6fr 1fr; margin-top:18px; align-items:start; }
.sizes { display:grid; grid-template-columns:repeat(3, 1fr); gap:16px; margin-top:16px; font-size:15px; color:var(--ink2); }
.sizes div { border-top:1px solid var(--grid); padding-top:8px; }
svg .bar.hl { fill:var(--s1); } svg .bar.mute { fill:var(--muted); fill-opacity:.55; }
svg .rowlabel.left { font-size:14px; fill:var(--ink); } svg .rowlabel .note { fill:var(--muted); font-size:12.5px; }
svg .rowlabel .strong { font-weight:600; }
"""


def render(d):
  return render_deck(deck(d), 'CGRA project check-in', 'scripts/make_checkin_slides.py', EXTRA_CSS)


def main():
  ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  ap.add_argument('--check', action='store_true', help='exit 1 if docs/checkin_slides.html is out of date')
  args = ap.parse_args()
  text = render(load())
  if args.check:
    ok = OUT.is_file() and OUT.read_text() == text
    print(f"make_checkin_slides --check: {OUT.relative_to(REPO)} {'up to date' if ok else 'is stale: run make slides'}")
    return 0 if ok else 1
  OUT.write_text(text)
  print(f'wrote {OUT.relative_to(REPO)} ({text.count("<section")} slides)')
  return 0


if __name__ == '__main__':
  sys.exit(main())
