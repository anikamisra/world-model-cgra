"""Cycle counts of the GRU block on each array, against the analytical model (spec §6 Step 5).

Usage (repo root): python3 eval/cycles.py
Reads results/step5/regression.json (start-to-done cycles of every regression step),
results/step3/analytical.json (the model), results/step3/mapping.csv (each kernel's testbench cycles)
and rtl/generated/<arch>/manifest.json (run table, scan-chain length). Writes results/step5/cycles.{csv,md}.

Per array, one block step:
  rtl_start_to_done   measured: from the edge that accepts start to the one that raises done (every
                      regression step of every file must give the same count: the schedule is static);
  rtl_with_host       + the host transfers of x in and h out, 2B words at 1 word per cycle (spec §6);
  model_*             results/step3/analytical.json: kernel = sum of II x trip count, config = loads x
                      scan-chain length;
  breakdown           config loads (loads x chain), kernel runs (each run's Step 3 testbench cycles:
                      release to the drain marker, minus II), and the controller's per-run overhead (that
                      II, the tail, and one cycle with the array stopped: the next run's first cycle,
                      load or release, follows it); `residual` is what these leave unexplained.
Full step = 8 block runs, reported as 8 x the block measurement (spec §3.4: one array instance per
block, its W_k resident), i.e. the array-cycles of one step; the 8 instances can run in parallel.
One instance running all 8 blocks in turn would also reload W, b and h per block (12,544 host words),
which is not counted. Rollout = 15 steps.
"""
import csv
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from golden import params as P  # noqa: E402

OUT = REPO / 'results' / 'step5'
FIELDS = ['arch', 'arch_opts', 'contexts', 'chain_bits', 'runs', 'config_loads', 'rtl_start_to_done', 'rtl_with_host',
          'model_kernel', 'model_config', 'model_total', 'rtl_minus_model', 'rtl_over_model', 'config_cycles',
          'kernel_cycles_tb', 'run_overhead', 'residual', 'config_share', 'full_step_rtl_with_host', 'rollout_rtl_with_host']


def main():
  reg = json.loads((OUT / 'regression.json').read_text())
  model = json.loads((REPO / 'results' / 'step3' / 'analytical.json').read_text())['arrays']
  step3 = {(r['kernel'], r['arch_opts']): r for r in csv.DictReader(open(REPO / 'results' / 'step3' / 'mapping.csv'))}
  rows = []
  for arch, s in reg['summary'].items():
    assert len(s['cycles']) == 1, f'{arch}: start-to-done differs between steps: {s["cycles"]}'
    m = json.loads((REPO / 'rtl' / 'generated' / arch / 'manifest.json').read_text())
    a = model[arch]
    ii = {k['kernel']: k['ii'] for k in m['kernels']}
    loads = sum(1 for i, r in enumerate(m['runs']) if i == 0 or m['runs'][i - 1]['kernel'] != r['kernel'])
    if m['runs'][0]['kernel'] == m['runs'][-1]['kernel']:
      loads -= 1  # the configuration loaded last stays in the array across steps (none of the schedules here)
    rtl = s['cycles'][0]
    config = loads * m['cfg_bits']
    kernel_tb = sum(int(step3[(r['kernel'], m['arch_opts'])]['kernel_cycles']) for r in m['runs'])
    overhead = sum(ii[r['kernel']] + r['tail'] + 1 for r in m['runs'])  # II (testbench offset), tail, one stop cycle
    rows.append(dict(
        arch=arch, arch_opts=m['arch_opts'], contexts=m['contexts'], chain_bits=m['cfg_bits'], runs=len(m['runs']),
        config_loads=loads, rtl_start_to_done=rtl, rtl_with_host=rtl + 2 * P.B, model_kernel=a['block_kernel_cycles'],
        model_config=a['block_config_cycles'], model_total=a['block_total_cycles'],
        rtl_minus_model=rtl - a['block_total_cycles'], rtl_over_model=round(rtl / a['block_total_cycles'], 4),
        config_cycles=config, kernel_cycles_tb=kernel_tb, run_overhead=overhead,
        residual=rtl - config - kernel_tb - overhead, config_share=round(config / rtl, 4),
        full_step_rtl_with_host=P.BLOCKS * (rtl + 2 * P.B),
        rollout_rtl_with_host=15 * P.BLOCKS * (rtl + 2 * P.B)))
  OUT.mkdir(parents=True, exist_ok=True)
  with open(OUT / 'cycles.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader()
    w.writerows(rows)
  md = ['# Cycle counts (Step 5)', '',
        'Machine-written by `eval/cycles.py` from `results/step5/regression.json` (RTL, every regression step), '
        '`results/step3/analytical.json` (model), `results/step3/mapping.csv` and `rtl/generated/<arch>/manifest.json`. '
        f'With host = start to done + 2B = {2 * P.B} words of host transfer (x in, h out) at 1 word per cycle. '
        'Full step = 8 block runs, reported as 8 x the block step (spec §3.4: one array instance per block, '
        'W_k resident), i.e. array-cycles; one instance running all 8 blocks in turn would also reload W, b and h, '
        f'{3 * P.B * P.B + 4 * P.B:,} words per block, which is not counted. Rollout = 15 steps.', '',
        '| Array | RTL: start to done | RTL: with host | Model: kernel + config | RTL - model | RTL / model | Full step (RTL, with host) | 15-step rollout (RTL, with host) |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['arch']} | {r['rtl_start_to_done']} | {r['rtl_with_host']} | {r['model_kernel']} + {r['model_config']} = "
              f"{r['model_total']} | {r['rtl_minus_model']} | {r['rtl_over_model']:.3f} | {r['full_step_rtl_with_host']} | "
              f"{r['rollout_rtl_with_host']} |")
  md += ['', 'Where the RTL\'s cycles go (one block step):', '',
         '| Array | Config loads x chain bits | Share of start to done | Kernel runs (Step 3 testbench cycles) | Per-run overhead (II + tail + 1 stop cycle) | Residual |',
         '| --- | --- | --- | --- | --- | --- |']
  for r in rows:
    md.append(f"| {r['arch']} | {r['config_loads']} x {r['chain_bits']} = {r['config_cycles']} | {100 * r['config_share']:.1f}% | {r['kernel_cycles_tb']} | "
              f"{r['run_overhead']} | {r['residual']} |")
  md.append('')
  (OUT / 'cycles.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
