// Native run of one Step 7 kernel on a memory image: the same C that CGRA-ME maps, compiled for the
// host. explore/dynhid0/run_tb.py uses it for the expected memory and outputs of the RTL testbench.
//   wm_native KERNEL IN.bin OUT.bin N [ARGS...]      prints the kernel's outputs, one per line
#define NATIVE 1
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WM_MEM_BYTES (1 << 17)
unsigned char wmcgra_mem[WM_MEM_BYTES];

#include "wm_mac3.c"
#include "wm_mac4.c"
#include "wm_mac5.c"
#include "wm_mac6.c"
#include "wm_mac7.c"
#include "wm_pre.c"
#include "wm_normact.c"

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
  else if (!strcmp(k, "wm_mac3")) wm_mac3(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac4")) wm_mac4(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac5")) wm_mac5(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac6")) wm_mac6(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_mac7")) wm_mac7(n, a[0], a[1], out);
  else if (!strcmp(k, "wm_pre")) wm_pre(n, a[0], a[1], a[2], out);
  else if (!strcmp(k, "wm_normact")) wm_normact(n, a[0], a[1], a[2], a[3], a[4], a[5]);
  else { fprintf(stderr, "unknown kernel %s\n", k); return 2; }
  f = fopen(argv[3], "wb");
  if (!f || fwrite(wmcgra_mem, 1, WM_MEM_BYTES, f) != WM_MEM_BYTES) { fprintf(stderr, "cannot write %s\n", argv[3]); return 2; }
  fclose(f);
  for (int i = 0; i < 16; i++) printf("%u\n", out[i]);
  return 0;
}
