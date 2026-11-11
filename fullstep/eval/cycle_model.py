"""Analytical cycle, memory and energy model of the full-step array (fullstep/docs/ARCH.md §4, §6).

For an array of R rows x L lanes of MAC PEs it maps every layer of the acting step, counts
cycles, and schedules the step two ways:
  in-order   : layers one after another; each layer's epilogue is fully exposed (simplest
               controller, an upper bound).
  overlapped : list schedule of the layer DAG on four resources (array, row SFUs, sampler,
               action unit): independent layers overlap their epilogues with the next MAC, a
               consumer streams its operands as soon as the producer's first normalized element
               exists, and obs0 / pol0 are split so their h' / tokens parts run early
               (accumulator kept across descriptors).
The constants below are design targets (pipeline depths of units that are not built yet); the
RTL phase replaces them with measured values. MAC counts and memory sizes are exact.

Usage: python -m fullstep.eval.cycle_model   ->  fullstep/results/cycles.{json,md}
"""
import dataclasses
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
RESULTS = ROOT / 'results'

# Presets (dreamerv3/configs.yaml at e01491f; walker-walk: obs 24, act 6).
PRESETS = {
    'size1m': dict(deter=512, hidden=64, stoch=32, classes=4, units=64, blocks=8, obs=24, act=6),
    'size12m': dict(deter=2048, hidden=256, stoch=32, classes=16, units=256, blocks=8, obs=24, act=6),
}

# Timing constants (cycles). Design targets, see ARCH.md §4.4.
CFG = 2          # descriptor fetch + decode per MAC task
PE_PIPE = 4      # PE pipeline fill (operand read -> multiply -> add -> acc)
T_SCALAR = 10    # norm scalar unit: LZD, eps add, rsqrt PWL, shift calc
T_PIPE3 = 6      # norm pass 3 latency to first output (2 multiplies, sigmoid PWL, multiply)
T_GATE = 12      # GRU gating unit pipeline (rc_cgra, Step 4)
T_SAMPLER = 8    # sampler pipeline (max, exp PWL, compare)
T_ACT = 12       # action unit pipeline (tanh / sigmoid PWL, ICDF, multiply-add)
T_SYMLOG = 6     # symlog pipeline
HOST_OVERHEAD = 4  # start / done handshake
CLOCK_MHZ = 500  # planning clock (rc_cgra synthesized at 1.43 ns in Nangate45)

# Energy per operation (45 nm, Horowitz ISSCC 2014 scaled; same ranges as the Step 4 estimate).
E_MAC_PJ = 0.9
E_READ_PJ = (2.5, 10.0)   # 16-bit read from a PE weight bank, low / high

# Logic area (um^2, Nangate45, logic only): synthesized parts from Step 4 of the rc_cgra work and
# estimates for the new units (marked).
AREA = dict(pe=4264, gate_unit=11711, rc_cgra_rest=0.518e6 - 64 * 4264 - 8 * 11711,
            norm_sfu_est=11711, scalar_unit_est=6000, sampler_est=15000, action_unit_est=10000,
            controller_est=10000)
SRAM_UM2_PER_BIT = 0.6    # assumption carried over from the Step 4 estimate


@dataclasses.dataclass
class Layer:
  name: str
  kind: str              # dense | block
  K: int                 # inputs (dense) or per-block inputs
  N: int                 # outputs (dense) or per-block outputs
  G: int = 1             # blocks
  gather: int = 0        # of K, how many are one-hot (only `active` of them are nonzero)
  active: int = 0
  epi: str = 'norm'      # norm | gru | raw | act
  bias: bool = True


def layers(d):
  S, C = d['stoch'], d['classes']
  Bk = d['deter'] // d['blocks']
  return [
      Layer('enc/mlp0', 'dense', d['obs'], d['units']),
      Layer('enc/mlp1', 'dense', d['units'], d['units']),
      Layer('enc/mlp2', 'dense', d['units'], d['units']),
      Layer('dyn/dynin0', 'dense', d['deter'], d['hidden']),
      Layer('dyn/dynin1', 'dense', S * C, d['hidden'], gather=S * C, active=S),
      Layer('dyn/dynin2', 'dense', d['act'], d['hidden']),
      Layer('dyn/dynhid0', 'block', Bk + 3 * d['hidden'], Bk, G=d['blocks']),
      Layer('dyn/dyngru', 'block', Bk, 3 * Bk, G=d['blocks'], epi='gru'),
      Layer('dyn/obs0', 'dense', d['deter'] + d['units'], d['hidden']),
      Layer('dyn/obslogit', 'dense', d['hidden'], S * C, epi='raw'),
      Layer('pol/mlp/linear0', 'dense', d['deter'] + S * C, d['units'], gather=S * C, active=S),
      Layer('pol/mlp/linear1', 'dense', d['units'], d['units']),
      Layer('pol/mlp/linear2', 'dense', d['units'], d['units']),
      Layer('pol/head (mean+stddev)', 'dense', d['units'], 2 * d['act'], epi='act'),
  ]


# ------------------------------------------------------------------ mapping

def mac_task(l, R, L, K_override=None, bias=None):
  """Cycles of the MAC phase of a layer (or of a K-slice of it) and its weight words per PE."""
  P = R * L
  K = l.K if K_override is None else K_override
  gather = 0 if K_override is not None and K_override != l.K else l.gather
  Keff = K - gather + (l.active if gather else 0)
  b = l.bias if bias is None else bias
  if l.kind == 'dense':
    s = 1
    while s * 2 <= R and l.N * s * 2 <= P:
      s *= 2           # K-split across row groups when N < P
    per_group = P // s
    passes = math.ceil(l.N / per_group)
    cyc = passes * (math.ceil(Keff / s) + int(b))
    words = passes * (math.ceil(K / s) + int(b))
    util_pes = min(l.N, per_group) * s
  else:
    if R >= l.G:
      rows_per_block = R // l.G
      passes = math.ceil(l.N / (rows_per_block * L))
      serial = 1
    else:
      serial = l.G // R
      passes = serial * math.ceil(l.N / L)
    cyc = passes * (Keff + int(b))
    words = passes * (K + int(b))
    util_pes = P
    s = 1
  return dict(cycles=cyc + CFG + PE_PIPE, mac_cycles=cyc, words_per_pe=words, ksplit=s,
              passes=passes, useful_macs=l.G * Keff * l.N if l.kind == 'block' else Keff * l.N,
              pe_busy=util_pes)


def tree(R):
  return max(1, math.ceil(math.log2(R))) + 1


def epilogue(l, R, L, ksplit):
  """(first-output latency, busy time) of the epilogue after the last MAC cycle."""
  Ntot = l.N * l.G
  red = int(math.log2(ksplit)) if ksplit > 1 else 0
  if l.epi == 'norm':
    per_row = math.ceil(Ntot / R)
    first = L + red + tree(R) + per_row + tree(R) + T_SCALAR + T_PIPE3
    return first, first + per_row
  if l.epi == 'gru':
    return L + T_GATE, L + T_GATE         # gating overlapped with the MAC tiles (rc_cgra)
  if l.epi == 'raw':                       # logits -> sampler (separate resource)
    return L + red + tree(R), L + red + tree(R)
  if l.epi == 'act':
    return L + red + T_ACT + l.N // 2, L + red + T_ACT + l.N // 2
  raise ValueError(l.epi)


# ------------------------------------------------------------------ schedules

def in_order(ls, R, L, d):
  total = math.ceil(d['obs'] / R) + T_SYMLOG
  rows = []
  for l in ls:
    m = mac_task(l, R, L)
    first, busy = epilogue(l, R, L, m['ksplit'])
    extra = (d['stoch'] + T_SAMPLER) if l.epi == 'raw' else 0
    c = m['cycles'] + busy + extra
    rows.append(dict(layer=l.name, mac=m['cycles'], epilogue=busy + extra, total=c))
    total += c
  return total, rows


def overlapped(ls, R, L, d):
  """List schedule of the layer DAG; returns (makespan, task timeline)."""
  by = {l.name: l for l in ls}
  S = d['stoch']
  # MAC tasks: (name, layer, K slice, bias, deps (task -> available-at key)).
  T = {}

  def mac(name, layer, K=None, bias=None, deps=()):
    T[name] = dict(kind='mac', layer=layer, K=K, bias=bias, deps=list(deps))

  def epi(name, layer, deps, res='epi'):
    T[name] = dict(kind='epi', layer=layer, deps=list(deps), res=res)

  T['symlog'] = dict(kind='fixed', dur=math.ceil(d['obs'] / R) + T_SYMLOG, deps=[], res='epi')
  mac('enc0', 'enc/mlp0', deps=['symlog'])
  epi('enc0e', 'enc/mlp0', ['enc0'])
  mac('enc1', 'enc/mlp1', deps=['enc0e'])
  epi('enc1e', 'enc/mlp1', ['enc1'])
  mac('enc2', 'enc/mlp2', deps=['enc1e'])
  epi('enc2e', 'enc/mlp2', ['enc2'])
  for i in range(3):
    mac(f'd{i}', f'dyn/dynin{i}')
    epi(f'd{i}e', f'dyn/dynin{i}', [f'd{i}'])
  mac('hid', 'dyn/dynhid0', deps=['d0e', 'd1e', 'd2e'])
  epi('hide', 'dyn/dynhid0', ['hid'])
  mac('gru', 'dyn/dyngru', deps=['hide'])
  epi('grue', 'dyn/dyngru', ['gru'], res='gate')
  mac('o_t', 'dyn/obs0', K=d['units'], bias=True, deps=['enc2e'])
  mac('o_h', 'dyn/obs0', K=d['deter'], bias=False, deps=['grue', 'o_t'])
  epi('oe', 'dyn/obs0', ['o_h'])
  mac('lg', 'dyn/obslogit', deps=['oe'])
  epi('lge', 'dyn/obslogit', ['lg'], res='drain')
  T['samp'] = dict(kind='fixed', dur=S + T_SAMPLER, deps=['lge'], res='sampler')
  mac('p0_h', 'pol/mlp/linear0', K=d['deter'], bias=True, deps=['grue'])
  mac('p0_z', 'pol/mlp/linear0', K=d['stoch'] * d['classes'], bias=False, deps=['samp', 'p0_h'])
  epi('p0e', 'pol/mlp/linear0', ['p0_z'])
  mac('p1', 'pol/mlp/linear1', deps=['p0e'])
  epi('p1e', 'pol/mlp/linear1', ['p1'])
  mac('p2', 'pol/mlp/linear2', deps=['p1e'])
  epi('p2e', 'pol/mlp/linear2', ['p2'])
  mac('hd', 'pol/head (mean+stddev)', deps=['p2e'])
  epi('hde', 'pol/head (mean+stddev)', ['hd'], res='act')

  # Durations and the time at which a task's output can be consumed.
  for name, t in T.items():
    if t['kind'] == 'mac':
      l = by[t['layer']]
      if t['K'] is not None:
        Ks = t['K']
        sub = dataclasses.replace(l, K=Ks, gather=Ks if (l.gather and Ks == l.gather) else 0,
                                  active=l.active if (l.gather and Ks == l.gather) else 0)
        m = mac_task(sub, R, L, bias=t['bias'])
      else:
        m = mac_task(l, R, L)
      t['dur'], t['ready'], t['res'], t['ksplit'] = m['cycles'], m['cycles'], 'array', m['ksplit']
    elif t['kind'] == 'epi':
      l = by[t['layer']]
      ks = mac_task(l, R, L)['ksplit']
      first, busy = epilogue(l, R, L, ks)
      t['dur'], t['ready'] = busy, first
    else:
      t['ready'] = t['dur']

  # Priority: longest path (by duration) to the end.
  succ = {n: [m for m, u in T.items() if n in u['deps']] for n in T}
  prio = {}

  def lp(n):
    if n not in prio:
      prio[n] = T[n]['dur'] + max([lp(m) for m in succ[n]] or [0])
    return prio[n]
  for n in T:
    lp(n)

  free = {}
  start, avail, end = {}, {}, {}
  done = set()
  t_now = 0
  while len(done) < len(T):
    ready = [n for n in T if n not in start and all(p in avail for p in T[n]['deps'])]
    # earliest feasible start for each ready task
    best = None
    for n in ready:
      est = max([avail[p] for p in T[n]['deps']] + [free.get(T[n]['res'], 0)])
      key = (est, -prio[n])
      if best is None or key < best[0]:
        best = (key, n, est)
    _, n, est = best
    start[n] = est
    end[n] = est + T[n]['dur']
    avail[n] = est + T[n]['ready']
    free[T[n]['res']] = end[n]
    done.add(n)
    t_now = max(t_now, end[n])
  timeline = sorted(((start[n], end[n], n, T[n]['res']) for n in T))
  return max(end.values()), timeline


# ------------------------------------------------------------------ report

def analyse(preset, R, L):
  d = PRESETS[preset]
  ls = layers(d)
  P = R * L
  per_layer = []
  words_pe = 0
  macs = 0
  dense_macs = 0
  weights = 0
  for l in ls:
    m = mac_task(l, R, L)
    words_pe += m['words_per_pe']
    macs += m['useful_macs']
    dense_macs += l.K * l.N * l.G
    weights += l.K * l.N * l.G + (l.N * l.G if l.bias else 0)
    per_layer.append(dict(layer=l.name, kind=l.kind, K=l.K, N=l.N, G=l.G, passes=m['passes'],
                          ksplit=m['ksplit'], mac_cycles=m['mac_cycles'],
                          useful_macs=m['useful_macs'],
                          utilization=m['useful_macs'] / (P * m['mac_cycles'])))
  scales = sum(l.N * l.G for l in ls if l.epi == 'norm')
  seq, seq_rows = in_order(ls, R, L, d)
  ovl, timeline = overlapped(ls, R, L, d)
  io_words = d['obs'] + math.ceil(d['act'] / 2) + HOST_OVERHEAD
  bank_depth = 1 << math.ceil(math.log2(words_pe))
  lower = math.ceil(macs / P)
  e_lo = (macs * E_MAC_PJ + macs * E_READ_PJ[0]) * 1e-6
  e_hi = (macs * E_MAC_PJ + macs * E_READ_PJ[1]) * 1e-6
  area_logic = (P * AREA['pe'] + R * (AREA['gate_unit'] + AREA['norm_sfu_est'])
                + AREA['rc_cgra_rest'] * (P / 64) + AREA['scalar_unit_est'] + AREA['sampler_est']
                + AREA['action_unit_est'] + AREA['controller_est'])
  sram_bits = P * words_pe * 16          # banks sized to the words they hold (not rounded up)
  return dict(
      preset=preset, rows=R, lanes=L, pes=P, clock_mhz=CLOCK_MHZ,
      useful_macs=macs, dense_macs=dense_macs, weight_words=weights, norm_scale_words=scales,
      mac_lower_bound_cycles=lower,
      in_order_cycles=seq + io_words, overlapped_cycles=ovl + io_words, host_io_cycles=io_words,
      in_order_us=(seq + io_words) / CLOCK_MHZ, overlapped_us=(ovl + io_words) / CLOCK_MHZ,
      mac_utilization_overlapped=macs / (P * ovl),
      words_per_pe=words_pe, bank_depth=bank_depth, sram_mbit=sram_bits / 2 ** 20,
      sram_mm2=sram_bits * SRAM_UM2_PER_BIT / 1e6, logic_mm2_est=area_logic / 1e6,
      energy_uj=(e_lo, e_hi), per_layer=per_layer, in_order_rows=seq_rows,
      timeline=[dict(start=s, end=e, task=n, unit=r) for s, e, n, r in timeline])


CONFIGS = [('size1m', 8, 8), ('size1m', 8, 16), ('size1m', 16, 8), ('size1m', 16, 16),
           ('size12m', 8, 8), ('size12m', 16, 16)]


def to_md(res):
  L = ['# Full acting step on the new array: cycles, memory, energy (analytical)', '',
       '<!-- Written by fullstep/eval/cycle_model.py. Do not edit. -->', '',
       f'Planning clock {CLOCK_MHZ} MHz. "in-order" = layers back to back with every epilogue exposed; '
       '"overlapped" = list schedule of the layer DAG (ARCH.md §4.4). Both include host I/O '
       '(observation in, action out). Unit pipeline depths are design targets, not measurements.', '',
       '| preset | array | PEs | useful MACs | MAC bound | in-order cycles | overlapped cycles | '
       'overlapped us | MAC use | words per PE bank | weight SRAM Mbit | energy uJ (est.) |',
       '|---|---|---|---|---|---|---|---|---|---|---|---|']
  for r in res:
    L.append(f'| {r["preset"]} | {r["rows"]}x{r["lanes"]} | {r["pes"]} | {r["useful_macs"]:,} | '
             f'{r["mac_lower_bound_cycles"]:,} | {r["in_order_cycles"]:,} | {r["overlapped_cycles"]:,} | '
             f'{r["overlapped_us"]:.2f} | {100 * r["mac_utilization_overlapped"]:.0f}% | '
             f'{r["words_per_pe"]:,} | {r["sram_mbit"]:.1f} | {r["energy_uj"][0]:.2f}-{r["energy_uj"][1]:.2f} |')
  base = res[0]
  L += ['', f'## Per layer: {base["preset"]}, {base["rows"]}x{base["lanes"]}', '',
        '| layer | kind | K | N | blocks | passes | K-split | MAC cycles | useful MACs | MAC use |',
        '|---|---|---|---|---|---|---|---|---|---|']
  for p in base['per_layer']:
    L.append(f'| {p["layer"]} | {p["kind"]} | {p["K"]} | {p["N"]} | {p["G"]} | {p["passes"]} | '
             f'{p["ksplit"]} | {p["mac_cycles"]:,} | {p["useful_macs"]:,} | {100 * p["utilization"]:.0f}% |')
  L += ['', f'## Overlapped schedule: {base["preset"]}, {base["rows"]}x{base["lanes"]}', '',
        '| start | end | task | unit |', '|---|---|---|---|']
  for t in base['timeline']:
    L.append(f'| {t["start"]} | {t["end"]} | {t["task"]} | {t["unit"]} |')
  L += ['', f'## In-order schedule: {base["preset"]}, {base["rows"]}x{base["lanes"]}', '',
        '| layer | MAC cycles | epilogue cycles | total |', '|---|---|---|---|']
  for t in base['in_order_rows']:
    L.append(f'| {t["layer"]} | {t["mac"]} | {t["epilogue"]} | {t["total"]} |')
  L += ['', f'Logic area estimate ({base["rows"]}x{base["lanes"]}): {base["logic_mm2_est"]:.2f} mm^2 '
        '(Nangate45; PE and GRU gating unit synthesized in the rc_cgra work, norm SFU, scalar unit, '
        f'sampler, action unit and controller estimated), weight SRAM {base["sram_mm2"]:.1f} mm^2 at '
        f'{SRAM_UM2_PER_BIT} um^2/bit (assumed).', '']
  return '\n'.join(L)


def main():
  res = [analyse(p, R, L) for p, R, L in CONFIGS]
  RESULTS.mkdir(parents=True, exist_ok=True)
  (RESULTS / 'cycles.json').write_text(json.dumps(res, indent=1))
  (RESULTS / 'cycles.md').write_text(to_md(res))
  print(to_md(res))


if __name__ == '__main__':
  main()
