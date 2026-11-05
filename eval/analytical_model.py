"""Analytical cycle model of the GRU step on each CGRA (spec §6 Step 3).

Usage (repo root): python3 eval/analytical_model.py
Reads results/step3/mapping.csv (II, bitstream bits, measured kernel cycles per mapping) and the
per-array kernel schedules in cgra/mappings.yaml; writes results/step3/analytical.{json,md}.

For each array, one block step is the schedule's sequence of kernel runs (a run is one pass of a
mapped loop; runs of the same kernel reuse its configuration):
  kernel cycles   sum over runs of II x trip count   (trip counts: MAC_ITERS = (B+D)*B for the MAC
                  kernels, GATE_ITERS = B + 1 for the others, golden/params.py), and, where the
                  functional testbench ran, the measured cycles (they add the pipeline fill);
  configuration   one scan-chain load per change of kernel in the sequence, at 1 bit per cycle, of
                  the array's whole chain: the RTL (Step 4, rtl/generated/<arch>/manifest.json
                  cfg_bits) runs every kernel on one array with CONTEXTS = the schedule's largest II,
                  so each load shifts CONTEXTS contexts (Step 5; Step 3 counted each kernel's own
                  bitstream, mapping.csv bitstream_bits);
  per full step   8 x the block step (one array instance runs one block, spec §3.4);
  per rollout     15 x the full step (imag_length 15); configurations are reloaded every step
                  unless the schedule is a single kernel.
size12m projection (analytical only, spec §6): B = 256, the same kernels with trip counts scaled
((B+D)*B and B+1) and the same II. W_k is 384 KB per block and no longer fits on-chip, so it is
streamed: each MAC iteration reads its schedule's W words; with STREAM_WORDS_PER_CYCLE words per cycle
from off-array memory, a MAC run takes max(II, words / bandwidth) cycles per iteration.
"""
import csv
import json
import math
import pathlib
import sys

import yaml

REPO = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from golden import params as P  # noqa: E402

OUT = REPO / 'results' / 'step3'
BLOCKS, ROLLOUT = P.BLOCKS, 15
STREAM_WORDS_PER_CYCLE = 1.0          # assumed off-array weight bandwidth for the size12m projection
MAC_KERNELS = {'gru_mac': 3, 'gru_mac1': 1}   # W words read per MAC iteration


def trips(kernel, B):
  base = kernel.split('_x')[0] if kernel.endswith('_x') else kernel
  return (B + P.MAC_DUMMY) * B if base in MAC_KERNELS else B + 1


def main():
  spec = yaml.safe_load((REPO / 'cgra' / 'mappings.yaml').read_text())
  rows = {}
  for r in csv.DictReader(open(OUT / 'mapping.csv')):
    if r['status'] == 'mapped':
      rows[(r['kernel'], r['arch'])] = r
  result = {}
  for arch, sched in spec['schedules'].items():
    runs = []
    for item in sched:
      k, n = (item.split(' x') + ['1'])[:2] if ' x' in item else (item, '1')
      runs += [k] * int(n)
    loads = [k for i, k in enumerate(runs) if i == 0 or runs[i - 1] != k]
    kernels = list(dict.fromkeys(runs))  # schedule order (a set's order varies per process)
    ii = {k: int(rows[(k, arch)]['ii']) for k in kernels}
    bits = {k: int(rows[(k, arch)]['bitstream_bits']) for k in kernels}
    chain = json.loads((REPO / 'rtl' / 'generated' / arch / 'manifest.json').read_text())['cfg_bits']
    meas = {k: rows[(k, arch)]['kernel_cycles'] for k in kernels}
    kernel_cyc = sum(ii[k] * trips(k, P.B) for k in runs)
    measured = sum(int(meas[k]) for k in runs) if all(meas[k] for k in runs) else None
    cfg_cyc = chain * len(loads)
    resident = len(kernels) == 1
    full = BLOCKS * kernel_cyc
    roll_kernel = ROLLOUT * full
    roll_cfg = (cfg_cyc if resident else ROLLOUT * cfg_cyc)
    # size12m projection
    B12 = 256
    k12 = 0
    for k in runs:
      base = k.split('_x')[0] if k.endswith('_x') else k
      per_iter = ii[k]
      if base in MAC_KERNELS:
        per_iter = max(ii[k], MAC_KERNELS[base] / STREAM_WORDS_PER_CYCLE)
      k12 += math.ceil(per_iter * trips(k, B12))
    result[arch] = dict(
        arch_opts=rows[(kernels[0], arch)]['arch_opts'], runs=runs, config_loads=loads,
        ii=ii, bitstream_bits=bits, chain_bits=chain, block_kernel_cycles=kernel_cyc, block_measured_cycles=measured,
        block_config_cycles=cfg_cyc, block_total_cycles=kernel_cyc + cfg_cyc,
        step_kernel_cycles=full, step_total_cycles=full + BLOCKS * cfg_cyc,
        rollout_kernel_cycles=roll_kernel, rollout_total_cycles=roll_kernel + BLOCKS * roll_cfg,
        size12m_block_kernel_cycles=k12)
  # Relative to the first schedule's array (the generic 4x4): ratio of its cycles to each array's.
  ref = next(iter(result.values()))
  for r in result.values():
    r['speedup_vs_' + next(iter(result))] = dict(
        step_kernel=round(ref['step_kernel_cycles'] / r['step_kernel_cycles'], 2),
        step_total=round(ref['step_total_cycles'] / r['step_total_cycles'], 2),
        size12m_block_kernel=round(ref['size12m_block_kernel_cycles'] / r['size12m_block_kernel_cycles'], 2))
  OUT.mkdir(parents=True, exist_ok=True)
  (OUT / 'analytical.json').write_text(json.dumps(dict(stream_words_per_cycle=STREAM_WORDS_PER_CYCLE,
                                                       arrays=result), indent=2) + '\n')
  md = ['# Analytical cycle model (Step 3)', '',
        'Machine-written by `eval/analytical_model.py` from `results/step3/mapping.csv`, the schedules in '
        '`cgra/mappings.yaml` and the scan-chain length of each array (`rtl/generated/<arch>/manifest.json`). Kernel '
        'cycles = II x trip count per run; configuration = one load of the array\'s whole scan chain (1 bit per cycle) '
        'per change of kernel (Step 5: the RTL runs every kernel on one array with the schedule\'s largest II as its '
        'contexts); full step = 8 blocks; rollout = 15 steps.', '',
        '| Array | Kernel runs per block step | Config loads x chain bits | Block: kernel cycles | Block: measured | Block: config cycles | Full step: kernel | Full step: with config | 15-step rollout: with config | size12m block: kernel (projected) |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
  for arch, r in result.items():
    seq = ', '.join(f"{k} (II {r['ii'][k]})" for k in dict.fromkeys(r['runs']))
    md.append(f"| {arch} ({r['arch_opts']}) | {len(r['runs'])}: {seq} | {len(r['config_loads'])} x {r['chain_bits']} | "
              f"{r['block_kernel_cycles']} | {r['block_measured_cycles'] or '-'} | {r['block_config_cycles']} | "
              f"{r['step_kernel_cycles']} | {r['step_total_cycles']} | {r['rollout_total_cycles']} | "
              f"{r['size12m_block_kernel_cycles']} |")
  first = next(iter(result))
  md += ['', f'Speedup over {first} (its cycles / the array\'s cycles):', '',
         '| Array | Full step: kernel | Full step: with config | size12m block: kernel |', '| --- | --- | --- | --- |']
  for arch, r in result.items():
    sp = r['speedup_vs_' + first]
    md.append(f"| {arch} | {sp['step_kernel']:.2f}x | {sp['step_total']:.2f}x | {sp['size12m_block_kernel']:.2f}x |")
  md += ['', f'size12m: B = 256, same kernels and II; W (384 KB per block) streamed at {STREAM_WORDS_PER_CYCLE:g} word '
         'per cycle per MAC run, so a MAC iteration costs max(II, W words per iteration / bandwidth).', '']
  (OUT / 'analytical.md').write_text('\n'.join(md))
  print('\n'.join(md))
  return 0


if __name__ == '__main__':
  sys.exit(main())
