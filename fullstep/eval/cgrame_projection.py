"""What would the full acting step cost on the CGRA-ME arrays of `main`, run the way `main` runs the GRU?

A projection, not a mapping: it reuses the throughputs those arrays *measured* on the GRU kernels
and charges every other layer as if it mapped equally well. It answers "how far is the existing
design from the full step, and which cost dominates", so it is deliberately optimistic for CGRA-ME:
  * every Linear runs at the MAC rate of the array's best GRU MAC kernel
    (gru 4x4: gru_mac, 3 MACs per iteration at II 2; HyCUBE 4x4: gru_mac1, 1 MAC per cycle);
  * every elementwise / reduction kernel costs what the measured gate kernels cost per element;
  * block layers run all 8 blocks per configuration (the "batching blocks" item of WRITEUP's
    future work), so each kernel type is loaded once per layer, not once per block;
  * nothing is charged for host I/O, the RNG quality, or the extra ops (exp, log, rsqrt, compare)
    the new kernels would need as custom FU ops.
Configuration: every change of kernel shifts the array's whole scan chain, 1 bit per cycle, as in
`rtl/gru_block.sv`.

Inputs (all committed): results/step3/mapping.csv (II, kernel cycles), results/step5/cycles.csv
(chain bits, controller overhead), results/step5/synth.json (slowest module path),
fullstep/results/kernel_inventory.json (layers and MACs of the acting step).

Usage: python -m fullstep.eval.cgrame_projection -> fullstep/results/cgrame_projection.{json,md}
"""
import csv
import json
import pathlib

REPO = pathlib.Path(__file__).resolve().parents[2]
RESULTS = REPO / 'fullstep' / 'results'

ARRAYS = {
    # array: (MAC kernel, MACs per MAC-kernel run, gate kernels used to price elementwise work)
    'gru4': ('gru_mac', 3 * 64 * 64, ('gru_gate_r_x', 'gru_gate_h_x')),
    'hycube4': ('gru_mac1', 64 * 64, ('gru_pre', 'gru_act', 'gru_rc', 'gru_blend')),
}
GATE_OUTPUTS = 64      # outputs per gate-kernel run (one block)

# The acting step as a sequence of kernel runs on one array, in program order.
# (kernel type, layer, elements it touches for elementwise kernels)


def program(inv):
  L = {l['layer']: l for l in inv['layers']}
  seq = [('elementwise', 'symlog', 24), ('elementwise', 'rng', 32 + 6)]

  def normed(name):
    l = L[name]
    n = l['N'] * l['blocks']
    seq.extend([('mac', name, 0), ('elementwise', name + ' RMSNorm sum of squares', n),
                ('elementwise', name + ' RMSNorm apply + SiLU', n)])
  for n in ('enc/mlp0', 'enc/mlp1', 'enc/mlp2', 'dyn/dynin0', 'dyn/dynin1', 'dyn/dynin2', 'dyn/dynhid0'):
    normed(n)
  seq.extend([('mac', 'dyn/dyngru', 0), ('elementwise', 'GRU gate r', 512), ('elementwise', 'GRU gate h', 512)])
  normed('dyn/obs0')
  seq.extend([('mac', 'dyn/obslogit', 0), ('elementwise', 'softmax (max, exp, sum)', 128),
              ('elementwise', 'inverse-CDF sample', 128)])
  for n in ('pol/mlp/linear0', 'pol/mlp/linear1', 'pol/mlp/linear2'):
    normed(n)
  seq.extend([('mac', 'pol/head/action/mean', 0), ('mac', 'pol/head/action/stddev', 0),
              ('elementwise', 'action head + Gaussian sample', 6)])
  return seq, L


def main():
  rows = list(csv.DictReader(open(REPO / 'results' / 'step3' / 'mapping.csv')))
  mapping = {(r['kernel'], r['arch']): r for r in rows if r['status'] == 'mapped'}
  cyc = {r['arch']: r for r in csv.DictReader(open(REPO / 'results' / 'step5' / 'cycles.csv'))}
  synth = json.load(open(REPO / 'results' / 'step5' / 'synth.json'))['arrays']
  inv = json.load(open(RESULTS / 'kernel_inventory.json'))
  seq, layers = program(inv)
  out = {}
  for arch, (mac_k, mac_per_run, gates) in ARRAYS.items():
    m = mapping[(mac_k, arch)]
    mac_rate = mac_per_run / int(m['kernel_cycles'])
    gate_cyc = sum(int(mapping[(g, arch)]['kernel_cycles']) for g in gates)
    per_elem = gate_cyc / GATE_OUTPUTS / len(gates)        # cycles per element per elementwise kernel
    chain = int(cyc[arch]['chain_bits'])
    run_ovh = int(cyc[arch]['run_overhead']) / int(cyc[arch]['runs'])
    clock_ps = synth[arch]['array']['max_delay_ps']
    mac_cycles = sum(layers[l]['macs'] for k, l, _ in seq if k == 'mac') / mac_rate
    elem_cycles = sum(n * per_elem for k, _, n in seq if k == 'elementwise')
    runs = len(seq)
    loads = 1 + sum(1 for a, b in zip(seq, seq[1:]) if (a[0], a[1]) != (b[0], b[1]))
    cfg_cycles = loads * chain
    total = mac_cycles + elem_cycles + cfg_cycles + runs * run_ovh
    # Eight arrays (one per block, the spec's instance count): MACs and elementwise work split 8 ways
    # at best; every array still loads every configuration.
    total8 = mac_cycles / 8 + elem_cycles / 8 + cfg_cycles + runs * run_ovh
    out[arch] = dict(
        mac_kernel=mac_k, mac_rate=mac_rate, elementwise_cycles_per_element=per_elem,
        chain_bits=chain, run_overhead=run_ovh, kernel_runs=runs, config_loads=loads,
        mac_cycles=round(mac_cycles), elementwise_cycles=round(elem_cycles),
        config_cycles=cfg_cycles, overhead_cycles=round(runs * run_ovh), total_cycles=round(total),
        config_share=cfg_cycles / total, clock_bound_ps=clock_ps,
        time_us_at_bound=total * clock_ps * 1e-6, total_cycles_8arrays=round(total8),
        time_us_8arrays_at_bound=total8 * clock_ps * 1e-6)
  res = dict(arrays=out, kernel_runs=[dict(kind=k, what=w, elements=n) for k, w, n in seq],
             dense_macs=sum(l['macs'] for l in inv['layers']))
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'cgrame_projection.json').write_text(json.dumps(res, indent=1))
  (RESULTS / 'cgrame_projection.md').write_text(to_md(res))
  print(to_md(res))


def to_md(r):
  L = ['# Projection: the full acting step on the CGRA-ME arrays of `main`', '',
       '<!-- Written by fullstep/eval/cgrame_projection.py. Do not edit. -->', '',
       'Optimistic by construction (see the script docstring): every layer at the measured GRU MAC '
       'rate, every elementwise kernel at the measured gate-kernel cost per element, blocks batched '
       'per configuration, no cost for the new custom ops. Configuration = whole scan chain per '
       'kernel change, 1 bit/cycle.', '',
       f'Dense MACs per acting step: {r["dense_macs"]:,}; kernel runs per step in this program: '
       f'{len(r["kernel_runs"])}.', '',
       '| | gru 4×4 | HyCUBE 4×4 |', '|---|---|---|']
  a, b = r['arrays']['gru4'], r['arrays']['hycube4']
  rows = [
      ('MAC kernel (measured on the GRU)', a['mac_kernel'], b['mac_kernel']),
      ('MACs per cycle', f'{a["mac_rate"]:.2f}', f'{b["mac_rate"]:.2f}'),
      ('elementwise cycles per element per kernel', f'{a["elementwise_cycles_per_element"]:.2f}',
       f'{b["elementwise_cycles_per_element"]:.2f}'),
      ('scan-chain bits per configuration load', f'{a["chain_bits"]:,}', f'{b["chain_bits"]:,}'),
      ('configuration loads per acting step', a['config_loads'], b['config_loads']),
      ('MAC cycles', f'{a["mac_cycles"]:,}', f'{b["mac_cycles"]:,}'),
      ('elementwise cycles', f'{a["elementwise_cycles"]:,}', f'{b["elementwise_cycles"]:,}'),
      ('configuration cycles', f'{a["config_cycles"]:,}', f'{b["config_cycles"]:,}'),
      ('controller overhead cycles', f'{a["overhead_cycles"]:,}', f'{b["overhead_cycles"]:,}'),
      ('**total cycles, one array**', f'**{a["total_cycles"]:,}**', f'**{b["total_cycles"]:,}**'),
      ('configuration share', f'{100 * a["config_share"]:.0f}%', f'{100 * b["config_share"]:.0f}%'),
      ('slowest module path (ps)', f'{a["clock_bound_ps"]:.0f}', f'{b["clock_bound_ps"]:.0f}'),
      ('time per acting step at that bound, one array', f'{a["time_us_at_bound"]:.0f} µs',
       f'{b["time_us_at_bound"]:.0f} µs'),
      ('total cycles, 8 arrays (work split 8 ways, loads not)', f'{a["total_cycles_8arrays"]:,}',
       f'{b["total_cycles_8arrays"]:,}'),
      ('time, 8 arrays', f'{a["time_us_8arrays_at_bound"]:.0f} µs', f'{b["time_us_8arrays_at_bound"]:.0f} µs'),
  ]
  for name, x, y in rows:
    L.append(f'| {name} | {x} | {y} |')
  L += ['', '## Kernel runs of one acting step (program order)', '', '| # | kind | what | elements |',
        '|---|---|---|---|']
  for i, k in enumerate(r['kernel_runs']):
    L.append(f'| {i + 1} | {k["kind"]} | {k["what"]} | {k["elements"] or "-"} |')
  L.append('')
  return '\n'.join(L)


if __name__ == '__main__':
  main()
