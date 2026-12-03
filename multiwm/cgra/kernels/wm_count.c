// wm_count: how many elements reach a threshold: cnt = #{j : x[j] >= t} (32-bit x >= 0, t >= 1).
// With x a CDF and t the scaled uniform draw, the sampled class is the group size minus cnt
// (inverse-CDF sampling); with x the trajectory values, a binary search over t selects the MPPI
// elites. Branch-free: the PE has no signed compare, so the sign bit of (t - 1) - x is added. That
// form counts nothing for x = 0 and nothing when the pipeline registers still hold 0, so the zero
// dummy, the zero tail and the fill of the pipeline leave cnt alone. Input: tm1 = t - 1.
#include "wm_kernel.h"

void wm_count(int n, int i_base, int tm1, unsigned *out) {
  unsigned cnt = 0;
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int e = tm1 - (int)LD32(i_base + SHL(j, 2));
    cnt += (unsigned)(e >> 31) & 1u;
  }
  out[0] = cnt;
}

#ifndef NATIVE
unsigned wm_out[1];
int main(void) { wm_count(64, 4096, 7, wm_out); return 0; }
#endif
