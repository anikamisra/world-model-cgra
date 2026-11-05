"""Step 5 plots and summary (spec §6 Step 5): results/step5/*.png and results/step5/summary.md.

Usage (repo root, host venv with matplotlib): .venv/bin/python eval/plots.py
Reads only results files written by committed scripts:
  results/step5/regression.json (tb/gru_block/run_regression.py), cycles.csv (eval/cycles.py),
  synth.json (eval/synth.py); results/step3/mapping.csv (cgra/map.py);
  results/step2/baseline.json (workload/baseline_timing.py).
Writes:
  cycles.png           cycles per block step on each array: configuration loads, kernel runs, controller
                       overhead (RTL), with the analytical model's total marked;
  area.png             synthesized standard-cell area per array: CGRA-ME's array and the controller;
  generic_kernels.png  II of the generic kernels (GEMV, FIR, ATAX) on each array;
  summary.md           the comparisons: generic vs specialized on the GRU step (cycles, utilization,
                       area) and on the generic kernels; the CPU and H100 reference (a different platform).
Colors: the reference categorical palette's first three slots (validated with the dataviz skill's
validate_palette.js, light mode); totals are labeled on the bars and every value is in summary.md.
"""
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from golden import params as P  # noqa: E402

OUT = REPO / 'results' / 'step5'
SURFACE, TEXT, TEXT2, GRID = '#fcfcfb', '#0b0b0b', '#52514e', '#e4e3df'
SERIES = ['#2a78d6', '#eb6834', '#1baf7a']  # categorical slots 1-3 (blue, orange, aqua)
NAMES = {'hycube4': 'HyCUBE 4x4\n(generic)', 'hycube8': 'HyCUBE 8x8\n(generic)', 'gru4': 'gru 4x4\n(specialized)'}
ORDER = ['hycube4', 'hycube8', 'gru4']


def style(ax, title, ylabel):
  ax.set_facecolor(SURFACE)
  ax.figure.set_facecolor(SURFACE)
  for side in ('top', 'right', 'left'):
    ax.spines[side].set_visible(False)
  ax.spines['bottom'].set_color(GRID)
  ax.tick_params(colors=TEXT2, length=0)
  ax.yaxis.grid(True, color=GRID, linewidth=1)
  ax.set_axisbelow(True)
  ax.set_title(title, color=TEXT, loc='left', fontsize=12, pad=18)
  ax.set_ylabel(ylabel, color=TEXT2)
  ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f'{v:,.0f}'))


def stacked(path, archs, parts, title, ylabel, marker=None, marker_label=None, subtitle=None):
  """parts: [(label, [value per arch])]; marker: [value per arch] drawn as a dot. One part: no legend."""
  fig, ax = plt.subplots(figsize=(7, 4.8), dpi=150)
  x = range(len(archs))
  bottom = [0.0] * len(archs)
  for i, (label, vals) in enumerate(parts):
    ax.bar(x, vals, width=0.38, bottom=bottom, color=SERIES[i], label=label, edgecolor=SURFACE, linewidth=2)
    bottom = [b + v for b, v in zip(bottom, vals)]
  for xi, total in zip(x, bottom):
    ax.annotate(f'{total:,.0f}', (xi, total), ha='center', va='bottom', color=TEXT, fontsize=9,
                xytext=(0, 4), textcoords='offset points')
  if marker:
    ax.scatter(list(x), marker, s=64, color=TEXT, edgecolors=SURFACE, linewidths=2, zorder=3, label=marker_label)
  ax.set_xticks(list(x), [NAMES[a] for a in archs], color=TEXT)
  style(ax, title, ylabel)
  ax.set_ylim(0, max(bottom + (marker or [])) * 1.15)
  if subtitle:
    ax.text(0, 1.02, subtitle, transform=ax.transAxes, color=TEXT2, fontsize=8, va='bottom')
  if len(parts) > 1 or marker:
    ax.legend(frameon=False, labelcolor=TEXT2, loc='upper center', bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=8)
  fig.tight_layout()
  fig.savefig(path, facecolor=SURFACE)
  plt.close(fig)


def main():
  cycles = {r['arch']: r for r in csv.DictReader(open(OUT / 'cycles.csv'))}
  synth = json.loads((OUT / 'synth.json').read_text())
  reg = json.loads((OUT / 'regression.json').read_text())
  mapping = list(csv.DictReader(open(REPO / 'results' / 'step3' / 'mapping.csv')))
  base = json.loads((REPO / 'results' / 'step2' / 'baseline.json').read_text())
  archs = [a for a in ORDER if a in cycles]
  arch_opts = {a: cycles[a]['arch_opts'] for a in archs}
  i = lambda r, k: int(r[k])  # noqa: E731

  # 1. cycles per block step
  stacked(OUT / 'cycles.png', archs,
          [('configuration loads (scan chain)', [i(cycles[a], 'config_cycles') for a in archs]),
           ('kernel runs', [i(cycles[a], 'kernel_cycles_tb') for a in archs]),
           ('controller overhead (drain tails, stop cycles)', [i(cycles[a], 'run_overhead') + i(cycles[a], 'residual')
                                                         for a in archs])],
          'Cycles per GRU block step (RTL, start to done)', 'cycles',
          marker=[i(cycles[a], 'model_total') for a in archs], marker_label='analytical model (kernel + config)')
  # 2. area
  arr = synth['arrays']
  ctl = [arr[a]['controller']['area_um2'] for a in archs]
  stacked(OUT / 'area.png', archs, [('array + controller', [arr[a]['total_area_um2'] for a in archs])],
          "Standard-cell area (Nangate45): CGRA-ME's array + controller", 'um^2',
          subtitle=f'controller {min(ctl):,.0f}-{max(ctl):,.0f} um^2 of it; scratchpad SRAM and configuration ROM not '
                   'included (synth.md)')
  # 3. generic kernels' II
  gk = ['gemv', 'fir', 'atax']
  ii = {(r['kernel'], r['arch_opts']): int(r['ii']) for r in mapping if r['status'] == 'mapped'}
  fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
  w = 0.18
  for j, k in enumerate(gk):
    xs = [n + (j - 1) * (w + 0.02) for n in range(len(archs))]
    vals = [ii.get((k, arch_opts[a]), 0) for a in archs]
    ax.bar(xs, vals, width=w, color=SERIES[j], label=k.upper(), edgecolor=SURFACE, linewidth=2)
    for xv, v in zip(xs, vals):
      ax.annotate(str(v), (xv, v), ha='center', va='bottom', color=TEXT, fontsize=9, xytext=(0, 3),
                  textcoords='offset points')
  ax.set_xticks(range(len(archs)), [NAMES[a] for a in archs], color=TEXT)
  style(ax, 'Initiation interval of the generic kernels (ClusteredMapper; lower is better)', 'II (cycles)')
  ax.set_ylim(0, 3)
  ax.yaxis.set_major_locator(matplotlib.ticker.MultipleLocator(1))
  ax.legend(frameon=False, labelcolor=TEXT2, loc='upper right', fontsize=8)
  fig.tight_layout()
  fig.savefig(OUT / 'generic_kernels.png', facecolor=SURFACE)
  plt.close(fig)

  write_summary(archs, cycles, synth, reg, mapping, base)
  return 0


def write_summary(archs, cycles, synth, reg, mapping, base):
  arr = synth['arrays']
  ref = archs[0]
  c = {a: int(cycles[a]['rtl_with_host']) for a in archs}
  area = {a: arr[a]['total_area_um2'] for a in archs}
  md = ['# Step 5 summary: verification and evaluation', '',
        'Machine-written by `eval/plots.py` from `results/step5/{regression.json,cycles.csv,synth.json}`, '
        '`results/step3/mapping.csv` and `results/step2/baseline.json`. Plots: `cycles.png`, `area.png`, '
        '`generic_kernels.png`. Power and energy: not measured.', '',
        '## Verification (`regression.md`)', '',
        '| Array | Vector files | Block steps | h words checked | Mismatches | Result |', '| --- | --- | --- | --- | --- | --- |']
  for a in archs:
    s = reg['summary'][a]
    md.append(f"| {a} | {s['files']} | {s['steps']} | {s['checked']} | {s['mismatches']} | {'PASS' if s['passed'] else 'FAIL'} |")
  md += ['', f"Blocks: {', '.join(map(str, reg['blocks']))}. Every committed directed case and closed-loop rollout, "
         'each run as one rollout without the host rewriting h, bit-exact against golden.fixed.', '',
         '## GRU step: generic vs specialized', '',
         '| Array | Cycles per block step (with host) | Full step (8 blocks) | 15-step rollout | Speedup vs ' + ref +
         ' | Area: array + controller (um^2) | Area x cycles vs ' + ref + ' | Slowest module path (ps) | Area x time vs ' + ref + ' (at that path) |',
         '| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
  for a in archs:
    md.append(f"| {a} | {c[a]:,} | {int(cycles[a]['full_step_rtl_with_host']):,} | {int(cycles[a]['rollout_rtl_with_host']):,} | "
              f"{c[ref] / c[a]:.2f}x | {area[a]:,.0f} | {area[a] * c[a] / (area[ref] * c[ref]):.2f} | "
              f"{arr[a]['array']['max_delay_ps']:.0f} | "
              f"{area[a] * c[a] * arr[a]['array']['max_delay_ps'] / (area[ref] * c[ref] * arr[ref]['array']['max_delay_ps']):.2f} |")
  md += ['', 'Full step: 8 block runs, one array instance per block with its W_k resident (spec §3.4), so it is '
         '8 x the block step in array-cycles (`cycles.md`). '
         'Area x cycles: standard-cell area times cycles per block step, relative to ' + ref + ' (lower is better; '
         'cells only, no SRAM, wiring or clock). The slowest module path is a lower bound on the clock period '
         '(`synth.md`): gru\'s fused multiply-add PE lengthens it, so the time comparison (area x cycles x that '
         'path) favours gru less than the cycle count does.', '',
         'Kernel utilization on each array (`results/step3/mapping.md`): ALU / memory-port / routing.', '',
         '| Array | Kernel | II | ALU | Mem | Routing |', '| --- | --- | --- | --- | --- | --- |']
  opts = {a: cycles[a]['arch_opts'] for a in archs}
  pct = lambda v: f'{100 * float(v):.1f}%'  # noqa: E731
  for a in archs:
    for r in mapping:
      if r['arch_opts'] == opts[a] and r['kernel'].startswith('gru_') and r['status'] == 'mapped':
        md.append(f"| {a} | `{r['kernel']}` | {r['ii']} | {pct(r['alu_util'])} | {pct(r['mem_util'])} | {pct(r['routing_util'])} |")
  md += ['', '## Generic kernels', '', '| Kernel | ' + ' | '.join(f'{a}: II / ALU / mem / routing' for a in archs) + ' |',
         '| --- | ' + ' | '.join('---' for _ in archs) + ' |']
  for k in ('gemv', 'fir', 'atax'):
    cells = []
    for a in archs:
      r = next((r for r in mapping if r['kernel'] == k and r['arch_opts'] == opts[a] and r['status'] == 'mapped'), None)
      cells.append(f"{r['ii']} / {pct(r['alu_util'])} / {pct(r['mem_util'])} / {pct(r['routing_util'])}" if r else '-')
    md.append(f"| {k.upper()} | " + ' | '.join(cells) + ' |')
  md += ['', 'Array area as above; the generic kernels need no controller or configuration ROM of the GRU schedule.', '',
         '## Reference: server CPU and H100 (a different platform, `results/step2/baseline.md`)', '',
         'JAX jit, float32, one GRU block step (B = 64): batch 1 per call, batch 1,024 per sample. CGRA columns: '
         'cycles per block step (with host) at the slowest module path\'s clock, an optimistic bound (the real '
         'period is longer), one array instance, int16 fixed point.', '',
         '| Platform | Block step, batch 1 (us) | Block step, per sample at batch 1,024 (us) |', '| --- | --- | --- |']
  rows = {(r['platform'], r['kernel'], r['batch']): r['median_us'] for r in base['rows']}
  for plat, name in (('cpu', base['platforms']['cpu']), ('cuda', base['platforms']['cuda'])):
    md.append(f"| {name} | {rows[(plat, 'block', 1)]:.2f} | {rows[(plat, 'block', 1024)] / 1024:.4f} |")
  for a in archs:
    us = c[a] * arr[a]['array']['max_delay_ps'] * 1e-6
    md.append(f"| CGRA {a} at <= {1e6 / arr[a]['array']['max_delay_ps']:.0f} MHz (bound) | >= {us:.1f} | >= {us:.1f} (no batching) |")
  md.append('')
  (OUT / 'summary.md').write_text('\n'.join(md))
  print('\n'.join(md))


if __name__ == '__main__':
  sys.exit(main())
