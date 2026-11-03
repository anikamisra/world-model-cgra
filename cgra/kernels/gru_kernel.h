// Fixed-point GRU block step (spec §2, §3.1) as C that CGRA-ME 2.0.1 can map (Step 3).
// Shared by every kernel in cgra/kernels/ and by native_test.c. The arithmetic matches
// golden/fixed.py bit for bit; the restructuring for CGRA-ME is described in docs/WRITEUP.md:
//   * integer byte addresses (one add per access) instead of array indexing (mul + add);
//   * branch-free saturation, abs and table index (CGRA-ME has no select or signed compare);
//   * no subtraction with a constant operand: v - c is written v + (-c) (the HyCUBE scheduler
//     model has no const -> sub latency rule);
//   * every loop-carried value is a single add feeding itself (ClusteredMapper's scheduler
//     cannot order longer recurrences), so the MAC keeps running sums instead of resetting.
#ifndef GRU_KERNEL_H
#define GRU_KERNEL_H
#include "gru_params.h"

#ifdef NATIVE
extern unsigned char wmcgra_mem[];   // native_test.c: the CGRA byte address space
#define MEMP(a) (wmcgra_mem + (a))
#else
#define MEMP(a) ((unsigned char *)(long)(a))
#endif
#define LD16(a) ((int)*(volatile short *)MEMP(a))
#define LD32(a) (*(volatile unsigned *)MEMP(a))
#define ST16(a, v) (*(volatile short *)MEMP(a) = (short)(v))
#define ST32(a, v) (*(volatile unsigned *)MEMP(a) = (unsigned)(v))

// Round to nearest (add half an LSB, then arithmetic shift), spec §3.1.
#define RND(v, k) (((v) + (1 << ((k) - 1))) >> (k))
// min(v, c) and max(v, c) for a constant c, branch-free.
#define MIN_C(v, c) ({ int d_ = (v) + (-(c)); (c) + (d_ & (d_ >> 31)); })
#define MAX_C(v, c) ({ int d_ = (v) + (-(c)); (c) + (d_ & ((d_ >> 31) ^ -1)); })
#define SAT16(v) MAX_C(MIN_C((v), 32767), -32768)
// Left shift without the C undefined behaviour of shifting a negative value.
#define SHL(v, k) ((int)((unsigned)(v) << (k)))

// Piecewise-linear tanh, Q4.11 in, Q0.15 out (spec §3.1; golden.fixed.tanh_fx):
// a = |x|; i = a >> 7; off = a & 127; mag = base[min(i,127)] + rnd(slope * off >> 11);
// mag = 32767 if i >= 128; mag = min(mag, 32767); restore the sign.
#define TANH_FX(xv) ({                                                                  \
  int x_ = (xv); int s_ = x_ >> 31; int a_ = (x_ ^ s_) - s_;                             \
  int i_ = a_ >> GRU_TANH_SEG_SHIFT; int off_ = a_ & GRU_TANH_OFF_MASK;                  \
  int lt_ = (i_ + (-GRU_TANH_SEGMENTS)) >> 31;            /* all ones if i < 128 */      \
  int ic2_ = SHL(MIN_C(i_, GRU_TANH_SEGMENTS - 1), 1);                                   \
  int m_ = LD16(GRU_CGRA_TBASE + ic2_)                                                   \
         + RND(LD16(GRU_CGRA_TSLOPE + ic2_) * off_, GRU_TANH_SLOPE_SHIFT);              \
  m_ = (m_ & lt_) | (GRU_TANH_MAX & (lt_ ^ -1));                                         \
  m_ = MIN_C(m_, GRU_TANH_MAX);                                                          \
  (m_ ^ s_) - s_; })
// sigmoid(v) = 0.5 tanh(v/2) + 0.5: t = rnd(v >> 1); s = sat16(rnd(tanh(t) >> 1) + 16384).
#define SIGMOID_FX(v) SAT16(RND(TANH_FX(RND((v), 1)), 1) + GRU_SIGMOID_HALF)

// Gate pre-activation of output jr for gate g (0 r, 1 c, 2 u), Q4.11:
// acc = S_g[jr + 1] - S_g[jr] (32-bit wraparound difference of the running sums) + (b << 11),
// pre = sat16(rnd(acc >> 13)). o2 = 2*jr and o4 = 4*jr are byte offsets.
#define PRE_FX(g, o2, o4) SAT16(RND(                                                     \
  (int)(LD32(GRU_CGRA_SUM + GRU_CGRA_SUM_STRIDE * (g) + 4 + (o4))                         \
      - LD32(GRU_CGRA_SUM + GRU_CGRA_SUM_STRIDE * (g) + (o4)))                            \
  + SHL(LD16(GRU_CGRA_BIAS + 2 * GRU_B * (g) + (o2)), GRU_BIAS_SHIFT), GRU_ACC2PRE_SHIFT))
// h + rnd(u * (c - h) >> 15), saturated to Q0.15.
#define BLEND_FX(h, u, c) SAT16((h) + RND((u) * ((c) - (h)), GRU_BLEND_SHIFT))
#endif
