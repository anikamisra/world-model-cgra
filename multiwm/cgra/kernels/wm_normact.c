// wm_normact: normalize, apply the learned scale, then an activation of the form y * gate(y).
//   y[j] = sat16(rnd(rnd((p[j] - mean) * inv >> 12) * g[j] >> 13))          (Q4.11)
//   out[j] = sat16(rnd(y * gate(y) >> 15))
// gate() is piecewise linear over the whole 16-bit range: 512 segments of 128, table entry
// (value, slope) at t_base + 4*segment. With the sigmoid table this is RMSNorm + SiLU (DreamerV3),
// with the tanh(softplus) table LayerNorm + Mish (TD-MPC2); a table of ones leaves the normalization.
// Inputs: the four bases, neg_mean = -mean and inv (from wm_pre's outputs, computed by the controller).
#include "wm_kernel.h"

void wm_normact(int n, int i_base, int g_base, int o_base, int t_base, int neg_mean, int inv) {
  for (int j = 0; j < n; j++) {
    //DFGLoop: loop
    int o2 = SHL(j, 1);
    int v = LD16(i_base + o2) + neg_mean;
    int y = RSAT_FX(RND(v * inv, 12) * LD16(g_base + o2), 13);
    int u = y + 32768;
    int t = t_base + SHL(u >> 7, 2);
    int g = LD16(t) + RND(LD16(t + 2) * (u & 127), 7);
    ST16(o_base + o2, RSAT_FX(y * g, 15));
  }
}

#ifndef NATIVE
int main(void) { wm_normact(64, 4096, 8192, 12288, 16384, -3, 4096); return 0; }
#endif
