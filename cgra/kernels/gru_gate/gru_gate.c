// gru_gate: the per-output epilogue in one loop (Step 3; see ../gru_kernel.h).
// Iteration j handles output jr = j - 1 (iteration 0 is a dummy that writes the pad word h[-1]):
//   pre_g = sat16(rnd((S_g[jr+1] - S_g[jr] + (b_g << 11)) >> 13));  r = sigmoid(pre_r);
//   c = tanh(sat16(rnd(r * pre_c >> 15)));  u = sigmoid(pre_u);  h = h + rnd(u * (c - h) >> 15)
#include "../gru_kernel.h"

void gru_gate(int n) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1) + (-2), o4 = SHL(j, 2) + (-4);
    int pr = PRE_FX(0, o2, o4), pc = PRE_FX(1, o2, o4), pu = PRE_FX(2, o2, o4);
    int r = SIGMOID_FX(pr);
    int c = TANH_FX(SAT16(RND(r * pc, GRU_RC_SHIFT)));
    int u = SIGMOID_FX(pu);
    int h = LD16(GRU_CGRA_H + o2);
    ST16(GRU_CGRA_H + o2, BLEND_FX(h, u, c));
  }
}

#ifndef NATIVE
int main(void) { gru_gate(GRU_GATE_ITERS); return 0; }
#endif
