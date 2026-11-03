// gru_pre: one gate's pre-activation (micro-kernel split; see ../gru_kernel.h). Run once per gate
// g with the inputs s_base = CGRA_SUM + g*SUM_STRIDE + 4*(MAC_DUMMY - 2), b_base = CGRA_BIAS +
// 2*B*g - 2 and o_base = output scratch slot - 2 (iteration j handles output jr = j - 1):
//   scr[jr] = sat16(rnd((S_g[jr+D] - S_g[jr+D-1] + (b_g[jr] << 11)) >> 13)), D = MAC_DUMMY.
#include "../gru_kernel.h"

void gru_pre(int n, int s_base, int b_base, int o_base) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1), o4 = SHL(j, 2);
    int acc = (int)(LD32(s_base + (o4 + 4)) - LD32(s_base + o4));
    ST16(o_base + o2, RSAT_FX(acc + SHL(LD16(b_base + o2), GRU_BIAS_SHIFT), GRU_ACC2PRE_SHIFT));
  }
}

#ifndef NATIVE
int main(void) { gru_pre(GRU_GATE_ITERS, GRU_CGRA_SUM + 4 * (GRU_MAC_DUMMY - 2), GRU_CGRA_BIAS - 2, GRU_CGRA_SCR - 2); return 0; }
#endif
