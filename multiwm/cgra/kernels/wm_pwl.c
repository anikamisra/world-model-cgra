// wm_pwl: a piecewise-linear function of every element: out[j] = f(sat16(x[j] + c)).
// Same table format as wm_normact. Used for exp (softmax, SimNorm and two-hot numerators after
// wm_gmax has centred the logits, MPPI weights), tanh and sigmoid of the action heads, reciprocals.
#include "wm_kernel.h"

void wm_pwl(int n, int i_base, int o_base, int t_base, int c) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    int u = SAT16(LD16(i_base + o2) + c) + 32768;
    int t = t_base + SHL(u >> 7, 2);
    ST16(o_base + o2, LD16(t) + RND(LD16(t + 2) * (u & 127), 7));
  }
}

#ifndef NATIVE
int main(void) { wm_pwl(64, 4096, 8192, 12288, 5); return 0; }
#endif
