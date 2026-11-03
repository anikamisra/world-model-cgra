// Native check of the Step 3 kernels (spec §6 Step 3): the same C as the CGRA-ME kernels, compiled
// with clang for the host, run on a memory image. Driven by cgra/native_check.py.
//
// Usage: native_test VARIANT IMAGE STEPS X OUT              (closed loop; cgra/native_check.py)
//        native_test kernel NAME IMAGE OUT_IMAGE [ARGS...]  (one kernel once on a memory image;
//                                                   the expected memory for tb/cgra_kernel/run_tb.py)
//   VARIANT  full:  gru_mac, gru_gate
//            split: gru_mac, gru_gate_a, gru_gate_b
//            micro: gru_mac1 x3, gru_pre x3, gru_act x3, gru_rc, gru_blend (generic arrays)
//   IMAGE  the initial CGRA byte address space (GRU_CGRA_MEM_BYTES bytes): W, b, h0, tanh table
//   STEPS  number of steps T
//   X      T * B int16 inputs (Q4.11), little-endian
//   OUT    written: T * B int16 values of h after each step (h is updated in place, never rewritten)
// Each step writes x_t into the X region, then runs gru_mac and the gate kernel(s) with the
// iteration counts the CGRA runs (GRU_MAC_ITERS, GRU_GATE_ITERS).
#define NATIVE 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "gru_params.h"

unsigned char wmcgra_mem[GRU_CGRA_MEM_BYTES];

#include "gru_mac/gru_mac.c"
#include "gru_gate/gru_gate.c"
#include "gru_gate_a/gru_gate_a.c"
#include "gru_gate_b/gru_gate_b.c"
#include "gru_mac1/gru_mac1.c"
#include "gru_pre/gru_pre.c"
#include "gru_act/gru_act.c"
#include "gru_rc/gru_rc.c"
#include "gru_blend/gru_blend.c"

#define SLOT GRU_CGRA_SCR_SLOT
// One step of the micro-kernel split: the sequence of runs (and IO inputs) the array executes.
static void micro_step(void) {
  for (int g = 0; g < 3; g++)
    gru_mac1(GRU_MAC_ITERS, GRU_CGRA_W + 2 * GRU_B * g - 2 * GRU_MAC_DUMMY, GRU_CGRA_SUM + GRU_CGRA_SUM_STRIDE * g);
  for (int g = 0; g < 3; g++)
    gru_pre(GRU_GATE_ITERS, GRU_CGRA_SUM + GRU_CGRA_SUM_STRIDE * g + 4 * (GRU_MAC_DUMMY - 2), GRU_CGRA_BIAS + 2 * GRU_B * g - 2,
            GRU_CGRA_SCR + SLOT * g - 2);
  gru_act(GRU_GATE_ITERS, GRU_CGRA_SCR + 0 * SLOT - 2, GRU_CGRA_SCR + 3 * SLOT - 2, 1);  // tanh(pre_r / 2)
  gru_act(GRU_GATE_ITERS, GRU_CGRA_SCR + 2 * SLOT - 2, GRU_CGRA_SCR + 4 * SLOT - 2, 1);  // tanh(pre_u / 2)
  gru_rc(GRU_GATE_ITERS);                    // rc = sat16(rnd(sigmoid(pre_r) * pre_c >> 15))
  gru_act(GRU_GATE_ITERS, GRU_CGRA_SCR + 5 * SLOT - 2, GRU_CGRA_SCR + 6 * SLOT - 2, 0);  // c = tanh(rc)
  gru_blend(GRU_GATE_ITERS);                 // h = blend(h, sigmoid(pre_u), c)
}

static void read_file(const char *path, void *buf, size_t n) {
  FILE *f = fopen(path, "rb");
  if (!f || fread(buf, 1, n, f) != n) { fprintf(stderr, "cannot read %zu bytes from %s\n", n, path); exit(2); }
  fclose(f);
}

static int run_one(const char *name, const char *in, const char *out, int nargs, char **args) {
  int a[3] = {0, 0, 0};
  for (int i = 0; i < nargs && i < 3; i++) a[i] = atoi(args[i]);
  read_file(in, wmcgra_mem, sizeof wmcgra_mem);
  if (strcmp(name, "gru_mac") == 0) gru_mac(GRU_MAC_ITERS);
  else if (strcmp(name, "gru_mac1") == 0) gru_mac1(GRU_MAC_ITERS, a[0], a[1]);
  else if (strcmp(name, "gru_pre") == 0) gru_pre(GRU_GATE_ITERS, a[0], a[1], a[2]);
  else if (strcmp(name, "gru_act") == 0) gru_act(GRU_GATE_ITERS, a[0], a[1], a[2]);
  else if (strcmp(name, "gru_rc") == 0) gru_rc(GRU_GATE_ITERS);
  else if (strcmp(name, "gru_blend") == 0) gru_blend(GRU_GATE_ITERS);
  else if (strcmp(name, "gru_gate") == 0) gru_gate(GRU_GATE_ITERS);
  else if (strcmp(name, "gru_gate_a") == 0) gru_gate_a(GRU_GATE_ITERS);
  else if (strcmp(name, "gru_gate_b") == 0) gru_gate_b(GRU_GATE_ITERS);
  else { fprintf(stderr, "unknown kernel %s\n", name); return 2; }
  FILE *f = fopen(out, "wb");
  if (!f || fwrite(wmcgra_mem, 1, sizeof wmcgra_mem, f) != sizeof wmcgra_mem) return 2;
  fclose(f);
  return 0;
}

int main(int argc, char **argv) {
  if (argc >= 5 && strcmp(argv[1], "kernel") == 0) return run_one(argv[2], argv[3], argv[4], argc - 5, argv + 5);
  if (argc != 6) { fprintf(stderr, "usage: native_test full|split|micro IMAGE STEPS X OUT\n"); return 2; }
  int split = strcmp(argv[1], "split") == 0, micro = strcmp(argv[1], "micro") == 0;
  if (!split && !micro && strcmp(argv[1], "full") != 0) { fprintf(stderr, "bad VARIANT\n"); return 2; }
  int steps = atoi(argv[3]);
  read_file(argv[2], wmcgra_mem, sizeof wmcgra_mem);
  short *x = malloc(sizeof(short) * GRU_B * steps);
  short *out = malloc(sizeof(short) * GRU_B * steps);
  read_file(argv[4], x, sizeof(short) * GRU_B * steps);
  for (int t = 0; t < steps; t++) {
    memcpy(wmcgra_mem + GRU_CGRA_X, x + GRU_B * t, sizeof(short) * GRU_B);
    if (micro) {
      micro_step();
    } else {
      gru_mac(GRU_MAC_ITERS);
      if (split) {
        gru_gate_a(GRU_GATE_ITERS);
        gru_gate_b(GRU_GATE_ITERS);
      } else {
        gru_gate(GRU_GATE_ITERS);
      }
    }
    memcpy(out + GRU_B * t, wmcgra_mem + GRU_CGRA_H, sizeof(short) * GRU_B);
  }
  FILE *f = fopen(argv[5], "wb");
  if (!f || fwrite(out, sizeof(short), (size_t)GRU_B * steps, f) != (size_t)GRU_B * steps) return 2;
  fclose(f);
  return 0;
}
