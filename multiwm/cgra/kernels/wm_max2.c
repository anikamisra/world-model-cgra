// wm_max2: maximum of adjacent pairs: out[k] = max(x[2k], x[2k + 1]). log2(G) passes give the
// maximum of every group of G = 2^g logits (softmax over classes, SimNorm groups, two-hot bins).
// The maximum is computed inside one iteration, branch-free, so no value is carried around the
// loop: CGRA-ME's scheduler cannot order a recurrence longer than one add.
#include "wm_kernel.h"

void wm_max2(int n, int i_base, int o_base) {
  for (int k = 0; k < n; k++) {
    //DFGLoop: loop
    int a = i_base + SHL(k, 2);
    int p = LD16(a), q = LD16(a + 2);
    int d = p - q;
    ST16(o_base + SHL(k, 1), q + (d & ((d >> 31) ^ -1)));
  }
}

#ifndef NATIVE
int main(void) { wm_max2(64, 4096, 8192); return 0; }
#endif
