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
