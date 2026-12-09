"""Step 7: one block of dyn/dynhid0 on main's three arrays, composed in the accounting of main's GRU block step.

    python3 explore/dynhid0/compose.py [--check]   -> results/step7/dynhid0_step.{json,md}

Inputs
  results/step7/dynhid0_map.csv          CGRA-ME mappings of the layer's kernels on main's arrays as built, each
                                         simulated on the generated RTL (explore/dynhid0/explore.py)
  results/step5/cycles.csv, synth.json   main's arrays: contexts, scan-chain bits, logic area, slowest path, and the
                                         measured GRU block step
  rtl/generated/<arch>/manifest.json     main's kernel schedule (used only to check the overhead formula)

The layer is the last input layer of the sequence model, dyn/dynhid0, for one block: 256 inputs -> 64 outputs,
then RMSNorm and SiLU (docs/RSSM_team_plan.md §2: [h_k, x0, x1, x2] -> dynhid0 -> RMSNorm over all 8 blocks -> SiLU).
Its output is the GRU's input x of that block. Kernels of one block step:
  dense    ceil(64 / U) runs of wm_mac<U>: U outputs per run share the input vector; 256 + 1 iterations per run
  pre      1 run: sums + bias -> 16-bit pre-activations, and the sum of squares (on an output pin)
  normact  1 run: scale by the reciprocal RMS and the learned gain, then SiLU from a table
The reciprocal RMS is one scalar per layer (RMSNorm runs over all 8 blocks = 512 values): the host would compute it
from the sums of squares between the pre and the normact runs, like the other host work of main's GRU step.

Cycles, as main counts them (results/step5/cycles.md):
  kernel run            II x iterations + pipeline fill. The fill is measured: kernel cycles of the RTL test minus
                        II x its iterations.
  controller overhead   per run II + (8 II + 64) + 1: main's controller as it is. check() reproduces main's
                        measured overhead of the GRU step with this formula.
  configuration         loads x scan-chain bits; one load per change of kernel (3 per block step).
The total is COMPOSED from these parts. It is not an RTL run of the whole step: main's gru_block has no schedule
for these kernels, and the dense kernel hands its sums over on IO pins, which the controller would have to store.
An array runs a kernel only if it has at least II contexts. main generates each array with the contexts its GRU
kernels need; where the layer needs more, the row says so and the scan chain is scaled to that many contexts.
--check recomputes the composition and compares it with the committed files (make verify-step7); writes nothing.
"""
import csv
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
RES = REPO / 'results' / 'step7'
K_IN, N_OUT = 256, 64                      # dyn/dynhid0, one block
ARRAYS = [('hycube4', 'hycube4', 'HyCUBE 4x4'), ('hycube8', 'hycube8', 'HyCUBE 8x8'), ('gru4', 'gru4', 'gru 4x4')]


def overhead(ii):
  return ii + (8 * ii + 64) + 1


def main_arrays():
  cyc = {r['arch']: r for r in csv.DictReader((REPO / 'results/step5/cycles.csv').open())}
  syn = json.loads((REPO / 'results/step5/synth.json').read_text())['arrays']
  out = {}
  for a, _, _ in ARRAYS:
    man = json.loads((REPO / f'rtl/generated/{a}/manifest.json').read_text())
    iis = {k['kernel']: k['ii'] for k in man['kernels']}
    runs = [r if isinstance(r, str) else r['kernel'] for r in man['runs']]
    out[a] = dict(contexts=int(cyc[a]['contexts']), chain_bits=int(cyc[a]['chain_bits']),
                  area_um2=syn[a]['total_area_um2'], path_ps=syn[a]['array']['max_delay_ps'],
                  gru_cycles=int(cyc[a]['rtl_start_to_done']), gru_config=int(cyc[a]['config_cycles']),
                  gru_runs_cycles=int(cyc[a]['kernel_cycles_tb']), gru_overhead=int(cyc[a]['run_overhead']),
                  gru_overhead_formula=sum(overhead(iis[k]) for k in runs))
  return out


def best(rows, arch, names):
  """The passing mapping with the most outputs per cycle (dense) or the smallest II (the others)."""
  ok = [r for r in rows if r['arch'] == arch and r['kernel'] in names and r['status'] == 'mapped'
        and r['testbench'] == 'PASS']
  if not ok:
    return None
  r = max(ok, key=lambda r: (int(r['macs_per_iter'] or 1) / int(r['ii']), -int(r['ii'])))
  ii, it = int(r['ii']), int(r['iterations'])
  return dict(kernel=r['kernel'], ii=ii, fill=int(r['kernel_cycles']) - ii * it, outputs=int(r['macs_per_iter'] or 0),
              bits_per_context=int(r['bitstream_bits']) // ii, pe_ops=int(r['ops']), mem_ops=int(r['mem_ops']))


def attempts(rows, arch, names):
  return [dict(kernel=r['kernel'], ii=int(r['ii']), status=r['status'], rtl=r['testbench'])
          for r in rows if r['arch'] == arch and r['kernel'] in names]


def study():
  rows = list(csv.DictReader((RES / 'dynhid0_map.csv').open()))
  M = main_arrays()
  out = dict(layer=dict(name='dyn/dynhid0, one block', inputs=K_IN, outputs=N_OUT, macs=K_IN * N_OUT), arrays={})
  for a, job, label in ARRAYS:
    m = M[a]
    mac = best(rows, job, [f'wm_mac{u}' for u in range(3, 8)])
    pre = best(rows, job, ['wm_pre', 'wm_pre_x'])
    act = best(rows, job, ['wm_normact', 'wm_normact_x'])
    d = dict(label=label, main=m, dense=mac, pre=pre, normact=act,
             attempts=dict(dense=attempts(rows, job, [f'wm_mac{u}' for u in range(3, 8)]),
                           pre=attempts(rows, job, ['wm_pre', 'wm_pre_x']),
                           normact=attempts(rows, job, ['wm_normact', 'wm_normact_x'])))
    if mac and pre and act:
      mac_runs = math.ceil(N_OUT / mac['outputs'])
      runs = [(mac, mac_runs, K_IN + 1), (pre, 1, N_OUT + 1), (act, 1, N_OUT + 1)]
      run_cyc = sum(n * (k['ii'] * it + k['fill']) for k, n, it in runs)
      ovh = sum(n * overhead(k['ii']) for k, n, _ in runs)
      need = max(k['ii'] for k, _, _ in runs)
      fits = need <= m['contexts']
      chain = m['chain_bits'] if fits else need * max(k['bits_per_context'] for k, _, _ in runs)
      cfg = 3 * chain
      total = cfg + run_cyc + ovh
      d.update(runs=mac_runs + 2, dense_runs=mac_runs, loads=3, contexts_needed=need, fits_as_built=fits,
               chain_bits=chain, config_cycles=cfg, run_cycles=run_cyc, overhead_cycles=ovh, cycles=total,
               dense_run_cycles=mac_runs * (mac['ii'] * (K_IN + 1) + mac['fill']),
               config_share=cfg / total, time_us=total * m['path_ps'] * 1e-6,
               macs_per_cycle_in_runs=K_IN * N_OUT / (mac_runs * (mac['ii'] * (K_IN + 1) + mac['fill'])))
    out['arrays'][a] = d
  base = out['arrays']['hycube4']
  for d in out['arrays'].values():
    if 'cycles' in d and 'cycles' in base:
      d['speed_vs_hycube4'] = base['cycles'] / d['cycles']
      d['area_time_vs_hycube4'] = (d['main']['area_um2'] * d['time_us']) / (base['main']['area_um2'] * base['time_us'])
  return out


def check(s):
  for a, d in s['arrays'].items():
    m = d['main']
    assert m['gru_overhead_formula'] == m['gru_overhead'], (a, m)        # the overhead formula is main's
    assert m['gru_config'] + m['gru_runs_cycles'] + m['gru_overhead'] == m['gru_cycles'], a
    if 'cycles' in d:
      assert d['config_cycles'] + d['run_cycles'] + d['overhead_cycles'] == d['cycles']


def report(s):
  A = s['arrays']
  cols = [a for a, _, _ in ARRAYS]
  f = lambda v: f'{v:,}'  # noqa: E731
  L = ['# Step 7: dyn/dynhid0 (dense layer, RMSNorm, SiLU) on main\'s arrays', '',
       'Machine-written by `explore/dynhid0/compose.py` from `results/step7/dynhid0_map.csv` and main\'s Step 5 results. '
       'A theoretical exploration: no golden model, no RTL run of the step.', '',
       f'Layer: {s["layer"]["name"]}: {s["layer"]["inputs"]} inputs, {s["layer"]["outputs"]} outputs, '
       f'{f(s["layer"]["macs"])} multiply-accumulates, then RMSNorm and SiLU. Kernels mapped with CGRA-ME 2.0.1 '
       '(ClusteredMapper) on the arrays exactly as main generates them and simulated one by one on the generated RTL '
       '(`dynhid0_map.md`). The cycles of the block step are composed from those runs in main\'s accounting; '
       'the step as a whole has not been run in RTL.', '',
       '| | ' + ' | '.join(A[a]['label'] for a in cols) + ' |', '| --- | --- | --- | --- |']

  def row(name, fn):
    L.append(f'| {name} | ' + ' | '.join(fn(A[a]) if 'cycles' in A[a] else 'does not map' for a in cols) + ' |')

  row('Dense kernel: outputs per iteration, II', lambda d: f'{d["dense"]["outputs"]}, II {d["dense"]["ii"]}')
  row('Pre-activation kernel, II', lambda d: f'{d["pre"]["kernel"]}, II {d["pre"]["ii"]}')
  row('Normalize + SiLU kernel, II', lambda d: f'{d["normact"]["kernel"]}, II {d["normact"]["ii"]}')
  row('Contexts needed / built on main', lambda d: f'{d["contexts_needed"]} / {d["main"]["contexts"]}'
      + ('' if d['fits_as_built'] else ' (one more context)'))
  row('Kernel runs', lambda d: f(d['runs']))
  row('Configuration loads x chain bits', lambda d: f'3 x {f(d["chain_bits"])} = {f(d["config_cycles"])}')
  row('Kernel runs, cycles', lambda d: f(d['run_cycles']))
  row('Controller overhead', lambda d: f(d['overhead_cycles']))
  row('**Block step, composed**', lambda d: f'**{f(d["cycles"])}**')
  row('Configuration share', lambda d: f'{100 * d["config_share"]:.1f}%')
  row('Speed vs HyCUBE 4x4', lambda d: f'{d["speed_vs_hycube4"]:.2f}x')
  row('Slowest path (ps), block step at that clock (us)', lambda d: f'{d["main"]["path_ps"]:.0f}, {d["time_us"]:.1f}')
  row('Area x time vs HyCUBE 4x4', lambda d: f'{d["area_time_vs_hycube4"]:.2f}')
  row('Multiply-accumulates per cycle inside the dense runs', lambda d: f'{d["macs_per_cycle_in_runs"]:.2f}')
  row('For comparison: main\'s GRU block step, measured', lambda d: f(d['main']['gru_cycles']))
  L += ['', '## Every mapping attempt', '', '| array | kernel | II | result | RTL test |', '| --- | --- | --- | --- | --- |']
  for a in cols:
    for part in ('dense', 'pre', 'normact'):
      for t in A[a]['attempts'][part]:
        L.append(f'| {A[a]["label"]} | {t["kernel"]} | {t["ii"]} | {t["status"]} | {t["rtl"]} |')
  L += ['', 'An array is charged with its own scan chain as main built it when the kernels fit its contexts; otherwise '
        'with one chain of the contexts the layer needs. Logic area and slowest path are main\'s (results/step5/synth.json) '
        'and do not include an added context.']
  return '\n'.join(L) + '\n'


def main():
  s = study()
  check(s)
  js, md = json.dumps(s, indent=1) + '\n', report(s)
  if '--check' in sys.argv:
    ok = all(p.is_file() and p.read_text() == t for p, t in ((RES / 'dynhid0_step.json', js), (RES / 'dynhid0_step.md', md)))
    print(f"compose.py --check: results/step7/dynhid0_step.* {'match' if ok else 'differ from'} the mappings")
    return 0 if ok else 1
  (RES / 'dynhid0_step.json').write_text(js)
  (RES / 'dynhid0_step.md').write_text(md)
  print(md)
  return 0


if __name__ == '__main__':
  sys.exit(main())
