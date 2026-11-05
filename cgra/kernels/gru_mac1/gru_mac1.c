// gru_mac1: one gate's running sum (micro-kernel split for the generic arrays; see ../gru_kernel.h
// and gru_mac.c). Same iteration space as gru_mac; run once per gate g with the inputs
//   w_base = CGRA_W + 2*B*g - 2*MAC_DUMMY (gate g's W columns, minus the dummy columns' bytes),
//   s_base = CGRA_SUM + g*SUM_STRIDE (its running-sum array).
// Each input is combined directly with a loop-variant value so LICM keeps it a plain input.
#include "../gru_kernel.h"
#if GRU_B != 64
#error "jj = k >> 6 below is k / B for B = 64 only"
#endif

void gru_mac1(int n, int w_base, int s_base) {
  unsigned s = 0;
  for (int k = 0; k < n; k++) {
    //DFGLoop: loop
    int i2 = SHL(k & (GRU_B - 1), 1);
    int jj = k >> 6;
    s += (unsigned)(LD16(GRU_CGRA_X + i2) * LD16(w_base + (i2 * (3 * GRU_B) + SHL(jj, 1))));
    ST32(s_base + SHL(jj, 2), s);
  }
}

#ifndef NATIVE
int main(void) { gru_mac1(GRU_MAC_ITERS, GRU_CGRA_W - 2 * GRU_MAC_DUMMY, GRU_CGRA_SUM); return 0; }
#endif
