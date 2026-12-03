// wm_gmax4: centre every group of 4 logits on its maximum: out[i] = x[i] - max(group) (<= 0).
// Generated with the MAC kernels' conventions. One iteration handles one group, so the maximum is
// computed inside the iteration (a balanced tree of branch-free max) and needs no loop-carried
// value: CGRA-ME's scheduler cannot order a recurrence longer than one add.
#include "wm_kernel.h"
#define WM_MAX(p, q) ({ int d_ = (p) - (q); (q) + (d_ & ((d_ >> 31) ^ -1)); })

void wm_gmax4(int n, int i_base, int o_base) {
  for (int k = 0; k < n; k++) {
    //DFGLoop: loop
    int s = SHL(k, 3);
    int a = i_base + s, o = o_base + s;
    int v0 = LD16(a);
    int v1 = LD16(a + 2);
    int v2 = LD16(a + 4);
    int v3 = LD16(a + 6);
    int m0_0 = WM_MAX(v0, v1);
    int m0_1 = WM_MAX(v2, v3);
    int m1_0 = WM_MAX(m0_0, m0_1);
    ST16(o, v0 - m1_0);
    ST16(o + 2, v1 - m1_0);
    ST16(o + 4, v2 - m1_0);
    ST16(o + 6, v3 - m1_0);
  }
}

#ifndef NATIVE
int main(void) { wm_gmax4(16, 4096, 8192); return 0; }
#endif
