// gru_act: tanh of a scratch array (micro-kernel split; see ../gru_kernel.h). Inputs:
// i_base, o_base (scratch slots - 2, so iteration j handles jr = j - 1) and sh (0 for tanh; 1 for
// the inner half of sigmoid, tanh(rnd(v >> 1))):  out[jr] = tanh((in[jr] + sh) >> sh).
#include "../gru_kernel.h"

void gru_act(int n, int i_base, int o_base, int sh) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    ST16(o_base + o2, TANH_FX((LD16(i_base + o2) + sh) >> sh));
  }
}

#ifndef NATIVE
int main(void) { gru_act(GRU_GATE_ITERS, GRU_CGRA_SCR - 2, GRU_CGRA_SCR - 2, 0); return 0; }
#endif
