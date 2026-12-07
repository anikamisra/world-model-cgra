// wm_pre: accumulator -> pre-activation, with the statistics a normalization needs.
//   t = rnd((acc[j] + (b[j] << 11)) >> 13);   p[j] = sat16(t);   ss = sum (t^2 >> 10);   sm = sum t
// acc: 32-bit words at a_base + 4*j (the dense runs' output pins, stored by an extended controller); b and p:
// 16 bit. ss and sm leave the loop as outputs; the host turns them into the mean and the reciprocal RMS
// that wm_normact takes as inputs. Element 0 is the zero dummy (acc[0] = b[0] = 0).
// The statistics use t, not p: while the pipeline fills, its registers hold 0, and the saturation
// constants would turn that into +-32768 on the way to the sums. t is 0 whenever its inputs are.
#include "wm_kernel.h"

void wm_pre(int n, int a_base, int b_base, int o_base, unsigned *out) {
  unsigned ss = 0, sm = 0;
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    int v = (int)LD32(a_base + SHL(j, 2)) + SHL(LD16(b_base + o2), GRU_BIAS_SHIFT);
    int t = RND(v, GRU_ACC2PRE_SHIFT);
    ST16(o_base + o2, SAT16(t));
    ss += (unsigned)((t * t) >> 10);
    sm += (unsigned)t;
  }
  out[0] = ss; out[1] = sm;
}

#ifndef NATIVE
unsigned wm_out[2];
int main(void) { wm_pre(64, 4096, 8192, 12288, wm_out); return 0; }
#endif
