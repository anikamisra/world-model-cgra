// wm_cumsum: running sum of a vector, kept per element: c[j] = x[0] + ... + x[j] (32 bit, wraps).
// Group sums are differences of two entries, and the entries of a group are its CDF, so one pass
// serves the grouped softmax normalizers (unimix, SimNorm) and categorical sampling.
#include "wm_kernel.h"

void wm_cumsum(int n, int i_base, int c_base) {
  unsigned c = 0;
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    c += (unsigned)LD16(i_base + SHL(j, 1));
    ST32(c_base + SHL(j, 2), c);
  }
}

#ifndef NATIVE
int main(void) { wm_cumsum(64, 4096, 8192); return 0; }
#endif
