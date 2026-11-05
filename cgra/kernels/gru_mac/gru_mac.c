// gru_mac: x_k . W_k for the three gates as running sums (Step 3; see ../gru_kernel.h).
// One flattened loop over k = jj*B + i, jj = 0..B+D-1 (column jj - D; blocks jj < D = MAC_DUMMY are
// dummies):   S_g += x[i] * W[i][g*B + jj - D];  S_g[jj] = S_g   (g = r, c, u)
// so S_g[jr + D] - S_g[jr + D - 1] is output jr's accumulator. The dummy blocks absorb the pipeline-fill
// transient of the array (an iteration issued twice while the pipeline fills only offsets every
// S_g equally), and drain iterations past the end write S_g[B + D ...] (pad). Sums wrap modulo 2^32; the differences are
// exact because every accumulator fits Q7.24.
#include "../gru_kernel.h"
#if GRU_B != 64
#error "jj = k >> 6 below is k / B for B = 64 only"
#endif

void gru_mac(int n) {
  unsigned sr = 0, sc = 0, su = 0;
  for (int k = 0; k < n; k++) {
    //DFGLoop: loop
    int i2 = SHL(k & (GRU_B - 1), 1);             // byte offset of x[i]
    int jj = k >> 6;                               // log2(B) = 6
    int x = LD16(GRU_CGRA_X + i2);
    int w = GRU_CGRA_W + i2 * (3 * GRU_B) + SHL(jj, 1) + (-2 * GRU_MAC_DUMMY);
    sr += (unsigned)(x * LD16(w));
    sc += (unsigned)(x * LD16(w + 2 * GRU_B));
    su += (unsigned)(x * LD16(w + 4 * GRU_B));
    int s = GRU_CGRA_SUM + SHL(jj, 2);
    ST32(s, sr);
    ST32(s + GRU_CGRA_SUM_STRIDE, sc);
    ST32(s + 2 * GRU_CGRA_SUM_STRIDE, su);
  }
}

#ifndef NATIVE
int main(void) { gru_mac(GRU_MAC_ITERS); return 0; }
#endif
