// Native check of the Step 3 kernels (spec §6 Step 3): the same C as the CGRA-ME kernels, compiled
// with clang for the host, run on a memory image. Driven by cgra/native_check.py.
//
// Usage: native_test GATE IMAGE STEPS X OUT       (closed loop; cgra/native_check.py)
//        native_test kernel NAME IMAGE OUT_IMAGE  (one kernel once on a memory image; the
//                                                   expected memory for tb/cgra_kernel/run_tb.py)
//   GATE   full (gru_gate) or split (gru_gate_a then gru_gate_b)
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

static void read_file(const char *path, void *buf, size_t n) {
  FILE *f = fopen(path, "rb");
  if (!f || fread(buf, 1, n, f) != n) { fprintf(stderr, "cannot read %zu bytes from %s\n", n, path); exit(2); }
  fclose(f);
}

static int run_one(const char *name, const char *in, const char *out) {
  read_file(in, wmcgra_mem, sizeof wmcgra_mem);
  if (strcmp(name, "gru_mac") == 0) gru_mac(GRU_MAC_ITERS);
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
  if (argc == 5 && strcmp(argv[1], "kernel") == 0) return run_one(argv[2], argv[3], argv[4]);
  if (argc != 6) { fprintf(stderr, "usage: native_test full|split IMAGE STEPS X OUT\n"); return 2; }
  int split = strcmp(argv[1], "split") == 0;
  if (!split && strcmp(argv[1], "full") != 0) { fprintf(stderr, "GATE must be full or split\n"); return 2; }
  int steps = atoi(argv[3]);
  read_file(argv[2], wmcgra_mem, sizeof wmcgra_mem);
  short *x = malloc(sizeof(short) * GRU_B * steps);
  short *out = malloc(sizeof(short) * GRU_B * steps);
  read_file(argv[4], x, sizeof(short) * GRU_B * steps);
  for (int t = 0; t < steps; t++) {
    memcpy(wmcgra_mem + GRU_CGRA_X, x + GRU_B * t, sizeof(short) * GRU_B);
    gru_mac(GRU_MAC_ITERS);
    if (split) {
      gru_gate_a(GRU_GATE_ITERS);
      gru_gate_b(GRU_GATE_ITERS);
    } else {
      gru_gate(GRU_GATE_ITERS);
    }
    memcpy(out + GRU_B * t, wmcgra_mem + GRU_CGRA_H, sizeof(short) * GRU_B);
  }
  FILE *f = fopen(argv[5], "wb");
  if (!f || fwrite(out, sizeof(short), (size_t)GRU_B * steps, f) != (size_t)GRU_B * steps) return 2;
  fclose(f);
  return 0;
}
