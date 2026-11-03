// gru_gate_a: first half of the split epilogue (Step 3; see ../gru_kernel.h and gru_gate.c).
// Iteration j handles output jr = j - 1 (iteration 0 is a dummy):
//   rc[jr] = sat16(rnd(sigmoid(pre_r) * pre_c >> 15));  u[jr] = sigmoid(pre_u)
#include "../gru_kernel.h"

void gru_gate_a(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2), o4 = SHL(j, 2) + (-4);
    int pr = PRE_FX(0, o2, o4), pc = PRE_FX(1, o2, o4), pu = PRE_FX(2, o2, o4);
    int r = SIGMOID_FX(pr);
    ST16(GRU_CGRA_RC + o2, SAT16(RND(r * pc, GRU_RC_SHIFT)));
    ST16(GRU_CGRA_U + o2, SIGMOID_FX(pu));
  }
}

#ifndef NATIVE
int main(void) { gru_gate_a(GRU_GATE_ITERS); return 0; }
#endif
