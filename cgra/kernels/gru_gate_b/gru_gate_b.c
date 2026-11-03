// gru_gate_b: second half of the split epilogue (Step 3; see ../gru_kernel.h and gru_gate.c).
// Iteration j handles output jr = j - 1 (iteration 0 is a dummy):
//   h[jr] = blend(h[jr], u[jr], tanh(rc[jr]))
#include "../gru_kernel.h"

void gru_gate_b(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2);
    int c = TANH_FX(LD16(GRU_CGRA_RC + o2));
    int u = LD16(GRU_CGRA_U + o2);
    int h = LD16(GRU_CGRA_H + o2);
    ST16(GRU_CGRA_H + o2, BLEND_FX(h, u, c));
  }
}

#ifndef NATIVE
int main(void) { gru_gate_b(GRU_GATE_ITERS); return 0; }
#endif
