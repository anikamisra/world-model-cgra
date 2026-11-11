"""Chris' gru 4x4 (main): where one block step's cycles go, and what each architecture change buys.

Part 1 reads main's committed measurements and classifies every op of the mapped gru_mac kernel by
its role (datapath, running-sum stores, address generation, loop control) from its DFG.
Part 2 is an analytical model of cumulative changes, each anchored on a measured gru4 number:
  A0  gru 4x4 as on main (measured RTL cycles, results/step5/cycles.csv)
  A1  + resident configurations (all three kernels' bitstreams held in the array, switched in one
        cycle) and hardware trip counts (no dummy iterations, drain markers or drain tails)
  A2  + an address generator per memory port and accumulator registers instead of running sums:
        the MAC kernel shrinks to its datapath (x, 3 W loads, 3 fused MACs) and maps at II 1; the
        two gate kernels read the accumulators and fuse into one kernel (II 2: 8 activation and
        saturation ops on the 4 activation PEs)
  A3  + two 16-bit weights per 32-bit memory word and a two-lane 16x16 MAC in each MAC PE:
        two outputs per iteration
  A4  weight-stationary 4x4: a private weight bank in each of the 16 PEs, x broadcast, every PE a
        MAC (rc_cgra's organization at 4x4), gating in a pipelined unit overlapped with the MACs
Model assumptions are the constants below; cycles of mapped kernels follow II x trip count +
the pipeline fill main measured.

Usage: python -m fullstep.eval.gru4_improve -> fullstep/results/gru4_improve.{json,md}
"""
import collections
import csv
import json
import math
import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
RESULTS = REPO / 'fullstep' / 'results'

B = 64                    # block size (size1m)
GATES = 3
MACS = B * 3 * B          # 12,288 per block step
PES = 16
PORTS = 8
HOST = 2 * B              # x in, h out, 1 word per cycle (main's convention)
SWITCH = 1                # cycles to switch between resident configurations (A1+)
RUN_START = 2             # cycles to start/stop a kernel run with a hardware trip count (A1+)
GATE_UNIT_TAIL = 12 + 16  # pipelined gating unit (rc_cgra, 12 stages) + the last 16 outputs, 1 per cycle (A4)
PE_PIPE = 4               # MAC PE pipeline fill (rc_cgra, A4)
# Clock: slowest module path. A0/A1 keep main's MAC PE (combinational 32x32 MUL -> ALU, measured);
# A2/A3 register the multiplier output, so the PE is bounded by main's plain PE (measured);
# A4 uses rc_cgra's synthesized critical path (16x16 MAC PE and pipelined gating unit; Nangate45,
# project_v1 Step 4: 1.43 ns).
PATH_A4_PS = 1430.0


def dfg_roles(path):
  """Classify the mapped ops of gru_mac's DFG by role (from the dataflow edges)."""
  s = path.read_text()
  ops = dict(re.findall(r'"?([\w.]+)"? \[opcode=(\w+)', s))
  edges = re.findall(r'"?([\w.]+)"? -> "?([\w.]+)"? \[operand=(\w+)\]', s)
  mapped = {n: o for n, o in ops.items() if o not in ('const', 'phi', 'input', 'icmp', 'br')}
  succ = collections.defaultdict(list)
  for a, b, opnd in edges:
    succ[a].append((b, opnd))
  role = {}
  for n, o in mapped.items():
    if o == 'load':
      role[n] = 'datapath: load (x or W)'
    elif o == 'store':
      role[n] = 'running sums: store'
  # Data multiplies and accumulates feed a store's data operand or a phi (the running sum).
  for n, o in mapped.items():
    if n in role:
      continue
    outs = succ[n]
    if o == 'mul' and any(ops.get(b) == 'add' and any(ops.get(c) in ('phi',) or opd2 == 'data'
                                                       for c, opd2 in succ[b]) for b, _ in outs):
      role[n] = 'datapath: multiply'
    elif o == 'add' and any(ops.get(b) == 'phi' for b, _ in outs) and any(opd == 'data' for _, opd in outs):
      role[n] = 'datapath: accumulate'
    elif o == 'add' and any(ops.get(b) == 'phi' for b, _ in outs):
      role[n] = 'loop control'
  # Everything feeding only store addresses = running-sum address ops; the rest = load addresses.
  def feeds(n, target_role, seen=None):
    seen = seen or set()
    for b, opd in succ[n]:
      if b in seen:
        continue
      seen.add(b)
      if role.get(b) == target_role and opd == 'addr':
        return True
      if b in mapped and b not in role and feeds(b, target_role, seen):
        return True
    return False
  for n, o in mapped.items():
    if n in role:
      continue
    if feeds(n, 'running sums: store') and not feeds(n, 'datapath: load (x or W)'):
      role[n] = 'running sums: address'
    else:
      role[n] = 'address generation (loads)'
  return collections.Counter(role.values()), len(mapped)


def main():
  cyc = {r['arch']: r for r in csv.DictReader(open(REPO / 'results' / 'step5' / 'cycles.csv'))}['gru4']
  maps = {r['kernel']: r for r in csv.DictReader(open(REPO / 'results' / 'step3' / 'mapping.csv'))
          if r['arch'] == 'gru4' and r['status'] == 'mapped'}
  synth = json.load(open(REPO / 'results' / 'step5' / 'synth.json'))['arrays']['gru4']
  mods = synth['array']['module_types']
  path_mac = mods['gru_peNESW_mac_U5']['delay_ps']
  path_plain = mods['gru_peNESW_U6']['delay_ps']
  roles, nops = dfg_roles(REPO / 'results' / 'step3' / 'dfg' / 'gru_mac.dot')

  k_mac = int(maps['gru_mac']['kernel_cycles'])
  k_gr = int(maps['gru_gate_r_x']['kernel_cycles'])
  k_gh = int(maps['gru_gate_h_x']['kernel_cycles'])
  ii_mac, ii_gr, ii_gh = (int(maps[k]['ii']) for k in ('gru_mac', 'gru_gate_r_x', 'gru_gate_h_x'))
  iters_mac, iters_gate = (B + 1) * B, B + 1
  fill_mac = k_mac - ii_mac * iters_mac
  fill_gr = k_gr - ii_gr * iters_gate
  fill_gh = k_gh - ii_gh * iters_gate
  chain = int(cyc['chain_bits'])

  pts = collections.OrderedDict()
  # A0: measured.
  pts['A0'] = dict(name='gru 4x4 on main (measured)', config=int(cyc['config_cycles']), mac=k_mac,
                   gate=k_gr + k_gh, overhead=int(cyc['run_overhead']), host=HOST, path=path_mac,
                   mac_ii=ii_mac, mac_per_cycle=MACS / k_mac,
                   sram=dict(loads=4 * iters_mac + 6 * iters_gate + 5 * iters_gate,
                             stores=3 * iters_mac + 2 * iters_gate))
  # A1: same kernels and IIs; no reload, no dummy iterations, no drain tails.
  pts['A1'] = dict(name='+ resident configurations, hardware trip counts', config=3 * SWITCH,
                   mac=ii_mac * B * B + fill_mac, gate=ii_gr * B + fill_gr + ii_gh * B + fill_gh,
                   overhead=3 * RUN_START, host=HOST, path=path_mac, mac_ii=ii_mac,
                   sram=dict(loads=4 * B * B + 6 * B + 5 * B, stores=3 * B * B + 2 * B))
  # A2: AGU + accumulators (bias preloaded). MAC: 4 loads, 3 fused MACs at II 1 (fill as measured);
  # 3 accumulator stores per output. One fused gate kernel: 4 loads (acc r, c, u; h), 1 store, and
  # 8 activation/saturation ops on the 4 activation PEs -> II 2; fill as gate_h's.
  pts['A2'] = dict(name='+ address generators, accumulators instead of running sums', config=2 * SWITCH,
                   mac=B * B + fill_mac, gate=2 * B + fill_gh, overhead=2 * RUN_START, host=HOST,
                   path=path_plain, mac_ii=1, sram=dict(loads=4 * B * B + 4 * B, stores=3 * B + B))
  # A3: two outputs per iteration (packed 16-bit weights, two-lane MAC).
  pts['A3'] = dict(name='+ two 16-bit weights per word, two-lane MAC PEs', config=2 * SWITCH,
                   mac=B * B // 2 + fill_mac, gate=2 * B + fill_gh, overhead=2 * RUN_START, host=HOST,
                   path=path_plain, mac_ii=1, sram=dict(loads=(1 + 3) * B * B // 2 + 4 * B, stores=3 * B + B))
  # A4: weight-stationary, 16 MAC PEs (12 outputs each, a bias row per output), gating overlapped.
  pts['A4'] = dict(name='weight-stationary 4x4, gating unit overlapped', config=0,
                   mac=(GATES * B // PES) * (B + 1) + PE_PIPE, gate=GATE_UNIT_TAIL, overhead=RUN_START,
                   host=HOST, path=PATH_A4_PS, mac_ii=1,
                   sram=dict(loads=GATES * B * (B + 1) + B + B, stores=B))
  base = None
  for k, p in pts.items():
    p['total'] = p['config'] + p['mac'] + p['gate'] + p['overhead'] + p['host']
    p['mac_per_cycle'] = MACS / p['mac']
    p['time_us'] = p['total'] * p['path'] * 1e-6
    p['clock_mhz'] = 1e6 / p['path']
    base = base or p
    p['speedup_cycles'] = base['total'] / p['total']
    p['speedup_time'] = base['time_us'] / p['time_us']
    p['sram_accesses'] = p['sram']['loads'] + p['sram']['stores']
    p['gru_step_one_array'] = 8 * p['total']
  res = dict(
      measured=dict(cycles=cyc, ii=dict(gru_mac=ii_mac, gru_gate_r_x=ii_gr, gru_gate_h_x=ii_gh),
                    fills=dict(gru_mac=fill_mac, gru_gate_r_x=fill_gr, gru_gate_h_x=fill_gh),
                    chain_bits=chain, path_ps=dict(mac_pe=path_mac, plain_pe=path_plain),
                    area_um2=synth['total_area_um2'],
                    pe_area_um2={k: v['area_um2'] for k, v in mods.items() if v['area_um2']}),
      gru_mac_ops=dict(total=nops, roles=dict(roles.most_common())),
      config_options=config_options(chain, (ii_mac, ii_gr, ii_gh), int(synth['contexts'])),
      points=pts)
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'gru4_improve.json').write_text(json.dumps(res, indent=1))
  (RESULTS / 'gru4_improve.md').write_text(to_md(res))
  print(to_md(res))


def config_options(chain, iis, contexts, bus=32):
  """Configuration cost per block step (3 kernel runs on main; 2 after A2) for a few loaders."""
  per_ctx = chain / contexts
  return [
      dict(option='1-bit scan chain, reloaded at every kernel switch (main)', cycles=3 * chain,
           context_slots=contexts, extra_bits=0),
      dict(option=f'{bus}-bit config bus from the same on-chip ROM', cycles=3 * math.ceil(chain / bus),
           context_slots=contexts, extra_bits=0),
      dict(option=f'main\'s 3 kernels resident (II {"+".join(map(str, iis))} = {sum(iis)} context slots), '
                  'switched by the context sequencer', cycles=3 * SWITCH, context_slots=sum(iis),
           extra_bits=round((sum(iis) - contexts) * per_ctx)),
      dict(option='A2\'s 2 kernels resident (MAC II 1 + fused gate II 2 = 3 slots, as today)', cycles=2 * SWITCH,
           context_slots=3, extra_bits=0),
  ]


def to_md(r):
  m = r['measured']
  L = ['# gru 4x4: where a block step goes, and what each change buys (size1m)', '',
       '<!-- Written by fullstep/eval/gru4_improve.py. Do not edit. -->', '',
       '## gru_mac ops by role (results/step3/dfg/gru_mac.dot)', '',
       '| role | ops |', '|---|---|']
  for k, v in r['gru_mac_ops']['roles'].items():
    L.append(f'| {k} | {v} |')
  L += [f'| **mapped ops** | **{r["gru_mac_ops"]["total"]}** |', '',
        '## Configuration options, per block step', '',
        '| option | cycles | context slots per PE | extra config bits (approx.) |', '|---|---|---|---|']
  for o in r['config_options']:
    L.append(f'| {o["option"]} | {o["cycles"]:,} | {o["context_slots"]} | {o["extra_bits"]:,} |')
  L += ['', f'Chain: {m["chain_bits"]:,} bits for {r["config_options"][0]["context_slots"]} contexts; extra bits '
        'scale the chain by the added context slots (an approximation: some chain bits are not per context).', '',
        '## Design points, one block step (cycles)', '',
        '| | change | config | MAC | gates | run overhead | host | **total** | MAC/cycle | MAC II | '
        'path (ps) | time (µs) | speedup (time) | SRAM accesses | 8 blocks on one array |',
        '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
  for k, p in r['points'].items():
    L.append(f'| {k} | {p["name"]} | {p["config"]:,} | {p["mac"]:,} | {p["gate"]:,} | {p["overhead"]:,} | '
             f'{p["host"]} | **{p["total"]:,}** | {p["mac_per_cycle"]:.2f} | {p["mac_ii"]} | {p["path"]:.0f} | '
             f'{p["time_us"]:.2f} | {p["speedup_time"]:.1f}× | {p["sram_accesses"]:,} | '
             f'{p["gru_step_one_array"]:,} |')
  L += ['', 'A0 is main\'s measured RTL (results/step5/cycles.csv, synth.json). A1–A4 are cumulative '
        'model points: kernel cycles = II × trip count + the pipeline fill measured on main; the path is main\'s '
        'measured MAC PE (A0, A1), main\'s plain PE once the multiplier output is registered (A2, A3), and '
        'rc_cgra\'s synthesized critical path (A4). SRAM accesses = scratchpad (A0–A3) or weight-bank (A4) reads '
        'and writes per block step. A full GRU step is 8 block steps: with 8 array instances (main\'s spec) its '
        'latency is one block step; on one array that holds all 8 blocks\' weights it is the last column (cycles).', '']
  return '\n'.join(L)


if __name__ == '__main__':
  main()
