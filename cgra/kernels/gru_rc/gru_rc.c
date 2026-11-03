// gru_rc: r * c_pre (micro-kernel split; see ../gru_kernel.h). r = sigpost(scr[3]) completes
// sigmoid(pre_r); rc = sat16(rnd(r * pre_c >> 15)) -> scr[5].
#include "../gru_kernel.h"

void gru_rc(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2);
    int r = SIGPOST_FX(LD16(GRU_CGRA_SCR + 3 * GRU_CGRA_SCR_SLOT + o2));
    ST16(GRU_CGRA_SCR + 5 * GRU_CGRA_SCR_SLOT + o2,
         RSAT_FX(r * LD16(GRU_CGRA_SCR + GRU_CGRA_SCR_SLOT + o2), GRU_RC_SHIFT));
  }
}

#ifndef NATIVE
int main(void) { gru_rc(GRU_GATE_ITERS); return 0; }
#endif
