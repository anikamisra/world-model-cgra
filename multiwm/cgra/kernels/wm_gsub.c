// wm_gsub: centre every element on a per-group value: out[j] = x[j] - m[j >> g].
// With m the group maxima from wm_max2, the result (<= 0) is what wm_pwl's exp table takes. The
// group size 2^g is an input, so one bitstream serves 4 classes, 8-wide SimNorm groups and bins.
// Group 0 (elements 0 .. 2^g - 1) is the zero dummy.
#include "wm_kernel.h"

void wm_gsub(int n, int i_base, int m_base, int o_base, int g) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    ST16(o_base + o2, LD16(i_base + o2) - LD16(m_base + SHL(j >> g, 1)));
  }
}

#ifndef NATIVE
int main(void) { wm_gsub(64, 4096, 8192, 12288, 3); return 0; }
#endif
