// wm_gmax8: centre every group of 8 logits on its maximum: out[i] = x[i] - max(group) (<= 0).
// Generated with the MAC kernels' conventions. One iteration handles one group, so the maximum is
// computed inside the iteration (a balanced tree of branch-free max) and needs no loop-carried
// value: CGRA-ME's scheduler cannot order a recurrence longer than one add.
#include "wm_kernel.h"
#define WM_MAX(p, q) ({ int d_ = (p) - (q); (q) + (d_ & ((d_ >> 31) ^ -1)); })

void wm_gmax8(int n, int i_base, int o_base) {
  for (int k = 0; k < n; k++) {
    //DFGLoop: loop
    int s = SHL(k, 4);
    int a = i_base + s, o = o_base + s;
    int v0 = LD16(a);
    int v1 = LD16(a + 2);
    int v2 = LD16(a + 4);
    int v3 = LD16(a + 6);
    int v4 = LD16(a + 8);
    int v5 = LD16(a + 10);
    int v6 = LD16(a + 12);
    int v7 = LD16(a + 14);
    int m0_0 = WM_MAX(v0, v1);
    int m0_1 = WM_MAX(v2, v3);
    int m0_2 = WM_MAX(v4, v5);
    int m0_3 = WM_MAX(v6, v7);
    int m1_0 = WM_MAX(m0_0, m0_1);
    int m1_1 = WM_MAX(m0_2, m0_3);
    int m2_0 = WM_MAX(m1_0, m1_1);
    ST16(o, v0 - m2_0);
    ST16(o + 2, v1 - m2_0);
    ST16(o + 4, v2 - m2_0);
    ST16(o + 6, v3 - m2_0);
    ST16(o + 8, v4 - m2_0);
    ST16(o + 10, v5 - m2_0);
    ST16(o + 12, v6 - m2_0);
    ST16(o + 14, v7 - m2_0);
  }
}

#ifndef NATIVE
int main(void) { wm_gmax8(16, 4096, 8192); return 0; }
#endif
