// wm_mul: elementwise product of two vectors: out[j] = sat16(rnd(a[j] * b[j] >> 15)).
// Normalizing by a per-group reciprocal (SimNorm), masking, the reset product of a GRU.
#include "wm_kernel.h"

void wm_mul(int n, int a_base, int b_base, int o_base) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    ST16(o_base + o2, RSAT_FX(LD16(a_base + o2) * LD16(b_base + o2), 15));
  }
}

#ifndef NATIVE
int main(void) { wm_mul(64, 4096, 8192, 12288); return 0; }
#endif
