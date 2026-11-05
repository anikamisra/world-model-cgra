// gru_gate_r: first half of the split epilogue (Step 3; see ../gru_kernel.h and gru_gate.c).
// Iteration j handles output jr = j - 1 (iteration 0 is a dummy that writes the pad word rc[-1]):
//   rc[jr] = sat16(rnd(sigmoid(pre_r) * pre_c >> 15))
// Six loads per iteration (two gates); the split keeps every kernel within the specialized
// array's eight memory ports (CGRA-ME's scheduler is not resource-aware, docs/WRITEUP.md, Step 3).
#include "../gru_kernel.h"

void gru_gate_r(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2), o4 = SHL(j, 2) + (-4);
    int r = SIGMOID_FX(PRE_FX(0, o2, o4));
    ST16(GRU_CGRA_RC + o2, RSAT_FX(r * PRE_FX(1, o2, o4), GRU_RC_SHIFT));
  }
}

#ifndef NATIVE
int main(void) { gru_gate_r(GRU_GATE_ITERS); return 0; }
#endif
