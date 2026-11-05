// gru_blend: the state update (micro-kernel split; see ../gru_kernel.h). u = sigpost(scr[4])
// completes sigmoid(pre_u); c = scr[6]; h[jr] = sat16(h + rnd(u * (c - h) >> 15)).
#include "../gru_kernel.h"

void gru_blend(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2);
    int h = LD16(GRU_CGRA_H + o2);
    int u = SIGPOST_FX(LD16(GRU_CGRA_SCR + 4 * GRU_CGRA_SCR_SLOT + o2));
    ST16(GRU_CGRA_H + o2, BLEND_FX(h, u, LD16(GRU_CGRA_SCR + 6 * GRU_CGRA_SCR_SLOT + o2)));
  }
}

#ifndef NATIVE
int main(void) { gru_blend(GRU_GATE_ITERS); return 0; }
#endif
