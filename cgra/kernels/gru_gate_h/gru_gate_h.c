// gru_gate_h: second half of the split epilogue (Step 3; see ../gru_kernel.h and gru_gate.c).
// Iteration j handles output jr = j - 1 (iteration 0 is a dummy that writes the pad word h[-1]):
//   h[jr] = blend(h[jr], sigmoid(pre_u), tanh(rc[jr]))
// Five loads per iteration (the u gate, rc, h).
#include "../gru_kernel.h"

void gru_gate_h(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2), o4 = SHL(j, 2) + (-4);
    int u = SIGMOID_FX(PRE_FX(2, o2, o4));
    int c = TANH_FX(LD16(GRU_CGRA_RC + o2));
    int h = LD16(GRU_CGRA_H + o2);
    ST16(GRU_CGRA_H + o2, BLEND_FX(h, u, c));
  }
}

#ifndef NATIVE
int main(void) { gru_gate_h(GRU_GATE_ITERS); return 0; }
#endif
