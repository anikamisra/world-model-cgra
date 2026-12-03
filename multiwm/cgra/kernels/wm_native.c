// Native run of one multiwm kernel on a memory image: the same C that CGRA-ME maps, compiled for the
// host. multiwm/cgra/run_tb.py uses it for the expected memory and outputs of the RTL testbench.
//   wm_native KERNEL IN.bin OUT.bin N [ARGS...]      prints the kernel's outputs, one per line
#define NATIVE 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WM_MEM_BYTES (1 << 17)
unsigned char wmcgra_mem[WM_MEM_BYTES];

#include "wm_mac1.c"
#include "wm_mac2.c"
#include "wm_mac3.c"
#include "wm_mac4.c"
#include "wm_mac5.c"
#include "wm_mac6.c"
#include "wm_mac7.c"
#include "wm_mac8.c"
#include "wm_mac9.c"
#include "wm_pre.c"
#include "wm_normact.c"
#include "wm_pwl.c"
#include "wm_cumsum.c"
#include "wm_count.c"
#include "wm_mul.c"
#include "wm_gmax4.c"
#include "wm_gmax8.c"
#include "wm_max2.c"
#include "wm_gsub.c"

int main(int argc, char **argv) {
  if (argc < 5) { fprintf(stderr, "usage: wm_native KERNEL IN OUT N [ARGS...]\n"); return 2; }
  const char *k = argv[1];
  int n = atoi(argv[4]), a[8] = {0};
  unsigned out[16] = {0};
  for (int i = 5; i < argc && i < 13; i++) a[i - 5] = atoi(argv[i]);
  FILE *f = fopen(argv[2], "rb");
  if (!f || fread(wmcgra_mem, 1, WM_MEM_BYTES, f) != WM_MEM_BYTES) { fprintf(stderr, "cannot read %s\n", argv[2]); return 2; }
  fclose(f);
  if (0) {}
  else if (!strcmp(k, "wm_mac1")) wm_mac1(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac2")) wm_mac2(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac3")) wm_mac3(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac4")) wm_mac4(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac5")) wm_mac5(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac6")) wm_mac6(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac7")) wm_mac7(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac8")) wm_mac8(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac9")) wm_mac9(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_pre")) wm_pre(n, a[0], a[1], a[2], out);
  else if (!strcmp(k, "wm_normact")) wm_normact(n, a[0], a[1], a[2], a[3], a[4], a[5]);
  else if (!strcmp(k, "wm_pwl")) wm_pwl(n, a[0], a[1], a[2], a[3]);
  else if (!strcmp(k, "wm_cumsum")) wm_cumsum(n, a[0], a[1]);
  else if (!strcmp(k, "wm_count")) wm_count(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mul")) wm_mul(n, a[0], a[1], a[2]);
  else if (!strcmp(k, "wm_gmax4")) wm_gmax4(n, a[0], a[1]);
  else if (!strcmp(k, "wm_gmax8")) wm_gmax8(n, a[0], a[1]);
  else if (!strcmp(k, "wm_max2")) wm_max2(n, a[0], a[1]);
  else if (!strcmp(k, "wm_gsub")) wm_gsub(n, a[0], a[1], a[2], a[3]);
  else { fprintf(stderr, "unknown kernel %s\n", k); return 2; }
  f = fopen(argv[3], "wb");
  if (!f || fwrite(wmcgra_mem, 1, WM_MEM_BYTES, f) != WM_MEM_BYTES) { fprintf(stderr, "cannot write %s\n", argv[3]); return 2; }
  fclose(f);
  for (int i = 0; i < 16; i++) printf("%u\n", out[i]);
  return 0;
}
