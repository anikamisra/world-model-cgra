"""Concrete kernel runs of one GRU block step on each array (Step 4 RTL integration).

cgra/mappings.yaml `schedules` gives each array's kernel sequence ("k xN" = N runs reusing k's
configuration). This module turns a sequence into runs: the kernel, the values of its inputs (the
micro-kernels' arguments, which CGRA-ME maps to IO pins) and its drain-marker address. CGRA-ME has
no trip count, so every kernel runs past its last real iteration into padded regions; the first
store of the first padded iteration (the drain marker) tells the controller the real work is done.
The inputs mirror cgra/kernels/native_test.c micro_step(), the drain markers the stop addresses of
tb/cgra_kernel/run_tb.py; the gru_block smoke test (tb/gru_block/) checks the whole sequence bit
for bit against golden.fixed.
"""
from golden import params as P

B, D = P.B, P.MAC_DUMMY


def slot(k):
  """Byte address of micro-kernel scratch slot k (params/gru_params.yaml cgra_memory SCR)."""
  return P.CGRA_SCR + P.CGRA_SCR_SLOT * k


# Inputs of the n-th run of each micro-kernel within a block step (gate g = 0 r, 1 c, 2 u).
MAC1 = [dict(w_base=P.CGRA_W + 2 * B * g - 2 * D, s_base=P.CGRA_SUM + P.CGRA_SUM_STRIDE * g) for g in range(3)]
PRE = [dict(s_base=P.CGRA_SUM + P.CGRA_SUM_STRIDE * g + 4 * (D - 2), b_base=P.CGRA_BIAS + 2 * B * g - 2,
            o_base=slot(g) - 2) for g in range(3)]
ACT = [dict(i_base=slot(0) - 2, o_base=slot(3) - 2, sh=1),   # tanh(pre_r / 2): sigmoid(r) = (1 + tanh) / 2
       dict(i_base=slot(2) - 2, o_base=slot(4) - 2, sh=1),   # tanh(pre_u / 2)
       dict(i_base=slot(5) - 2, o_base=slot(6) - 2, sh=0)]   # tanh(rc)
ARGS = {'gru_mac1': MAC1, 'gru_pre': PRE, 'gru_act': ACT}
ARG_ORDER = {'gru_mac1': ['w_base', 's_base'], 'gru_pre': ['s_base', 'b_base', 'o_base'],
             'gru_act': ['i_base', 'o_base', 'sh']}


def base(kernel):
  """The C kernel behind a job kernel name (custom-op variants end in _x)."""
  return kernel[:-2] if kernel.endswith('_x') else kernel


def drain(kernel, args):
  """Drain-marker address: the first store of the first padded iteration."""
  k = base(kernel)
  if k == 'gru_mac1':
    return args['s_base'] + 4 * (B + D)
  if k in ('gru_pre', 'gru_act'):
    return args['o_base'] + 2 + 2 * B
  return {'gru_mac': P.CGRA_SUM + 2 * P.CGRA_SUM_STRIDE + 4 * (B + D), 'gru_rc': slot(5) + 2 * B,
          'gru_blend': P.CGRA_H + 2 * B, 'gru_gate': P.CGRA_H + 2 * B, 'gru_gate_r': P.CGRA_RC + 2 * B,
          'gru_gate_h': P.CGRA_H + 2 * B}[k]


def iterations(kernel):
  return P.MAC_ITERS if base(kernel) in ('gru_mac', 'gru_mac1') else P.GATE_ITERS


def expand(schedule):
  """["gru_mac1 x3", "gru_pre", ...] -> one kernel name per run."""
  out = []
  for item in schedule:
    k, _, n = item.partition(' x')
    out += [k.strip()] * int(n or 1)
  return out


def runs(schedule):
  """One dict per run: kernel, args (input name -> value), drain address."""
  seen = {}
  out = []
  for k in expand(schedule):
    n = seen.get(base(k), 0)
    seen[base(k)] = n + 1
    args = dict(ARGS[base(k)][n]) if base(k) in ARGS else {}
    out.append(dict(kernel=k, args=args, drain=drain(k, args)))
  return out


# ---------------------------------------------------------------- drain tails (rtl/gen_rtl.py)

def _span(lo, n):
  return set(range(lo, lo + n))


def _sums(g):
  """Running sums S_g[0 .. B + D) of gate g, the MAC kernels' output (bytes)."""
  return _span(P.CGRA_SUM + P.CGRA_SUM_STRIDE * g, 4 * (B + D))


def _gate_out(base_addr):
  """A gate kernel's B outputs from base_addr, and its dummy iteration's store just before them."""
  return _span(base_addr, 2 * B), _span(base_addr - 2, 2)


def footprint(kernel, args):
  """(reads, writes, junk writes) of one run, as byte sets, real iterations only.

  Reads are what the run's real outputs depend on; writes its real outputs; junk writes the dummy
  iteration's store (gate kernels, one word before the outputs). The drain tail is added by
  check_drain_tails.
  """
  k = base(kernel)
  tables = _span(P.CGRA_TBASE, P.CGRA_TBASE_BYTES) | _span(P.CGRA_TSLOPE, P.CGRA_TSLOPE_BYTES)
  bias = lambda g: _span(P.CGRA_BIAS + 2 * B * g, 2 * B)  # noqa: E731
  slot_out = lambda s: _span(slot(s), 2 * B)  # noqa: E731
  h = _span(P.CGRA_H, 2 * B)
  if k in ('gru_mac', 'gru_mac1'):
    gates = range(3) if k == 'gru_mac' else [(args['s_base'] - P.CGRA_SUM) // P.CGRA_SUM_STRIDE]
    return (_span(P.CGRA_X, 2 * B) | _span(P.CGRA_W, P.CGRA_W_BYTES),
            set().union(*(_sums(g) for g in gates)), set())
  if k == 'gru_pre':
    g = (args['s_base'] - P.CGRA_SUM) // P.CGRA_SUM_STRIDE
    out, junk = _gate_out(args['o_base'] + 2)
    return _sums(g) | bias(g), out, junk
  if k == 'gru_act':
    out, junk = _gate_out(args['o_base'] + 2)
    return _span(args['i_base'] + 2, 2 * B) | tables, out, junk
  if k == 'gru_rc':
    out, junk = _gate_out(slot(5))
    return slot_out(3) | slot_out(1), out, junk
  if k == 'gru_blend':
    out, junk = _gate_out(P.CGRA_H)
    return h | slot_out(4) | slot_out(6), out, junk
  if k == 'gru_gate_r':
    out, junk = _gate_out(P.CGRA_RC)
    return _sums(0) | _sums(1) | bias(0) | bias(1) | tables, out, junk
  if k == 'gru_gate_h':
    out, junk = _gate_out(P.CGRA_H)
    return _sums(2) | bias(2) | _span(P.CGRA_RC, 2 * B) | h | tables, out, junk
  if k == 'gru_gate':
    out, junk = _gate_out(P.CGRA_H)
    return set().union(*(_sums(g) | bias(g) for g in range(3))) | h | tables, out, junk
  raise ValueError(f'no footprint for {kernel}')


def drain_tail(kernel, drain_addr, ii, tail):
  """Bytes the stores after the drain marker can reach while the array runs `tail` more cycles.

  At most one store per store op every II cycles: floor((tail + 1) / II) + 1 stores counting the
  marker (one cycle of margin for the stop). Gate kernels store one word per iteration; the MAC
  kernels move to the next running sum every B iterations (gru_mac: in all three gates).
  """
  n = (tail + 1) // ii + 1
  k = base(kernel)
  if k in ('gru_mac', 'gru_mac1'):
    span = 4 * (-(-n // B) + 1)
    gates = range(3) if k == 'gru_mac' else [None]
    return set().union(*(_span(drain_addr - (2 - g) * P.CGRA_SUM_STRIDE if g is not None else drain_addr, span)
                         for g in gates))
  return _span(drain_addr, 2 * n)


def check_drain_tails(runs_, ii, tail_cycles, steps=2):
  """Check that no run reads a byte a dummy iteration or a drain tail wrote, unless rewritten first.

  runs_: schedule.runs(); ii: kernel -> II; tail_cycles: II -> cycles after the drain marker. Walks
  `steps` consecutive block steps (the host rewrites x before each and reads h after each, so h must
  be clean then). Returns the bytes junk writes leave outside their own run's region (a report);
  raises ValueError on a conflict.
  """
  junk = set()
  stray = set()
  x = _span(P.CGRA_X, 2 * B)
  for step in range(steps):
    junk -= x  # the host writes x before start
    for i, r in enumerate(runs_):
      reads, writes, dummy = footprint(r['kernel'], r['args'])
      tail = drain_tail(r['kernel'], r['drain'], ii[r['kernel']], tail_cycles(ii[r['kernel']]))
      bad = reads & junk
      if bad:
        raise ValueError(f"step {step} run {i} ({r['kernel']}) reads bytes {min(bad)}..{max(bad)} that a dummy "
                         'iteration or drain tail of an earlier run wrote (cgra/schedule.py check_drain_tails)')
      junk = (junk - writes) | dummy | tail
      stray |= (dummy | tail) - writes
    bad = junk & _span(P.CGRA_H, 2 * B)
    if bad:
      raise ValueError(f'step {step}: h bytes {min(bad)}..{max(bad)} hold drain-tail data when the host reads h')
  return stray
