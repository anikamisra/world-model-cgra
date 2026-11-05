// Step 0 IR probe: a loop with branch-free clamp/abs, run through the InstCombine-free pipeline
// and CGRA-ME's DFG pass. The DFG must contain only ops CGRA-ME supports (no select/intrinsics).
static short *x = (short *)0x100;
static short *y = (short *)0x400;
__attribute__((noinline)) void kern(int n) {
  for (int i = 0; i < n; i++) {
    //DFGLoop: loop
    int v = x[i] * 3 + 5;
    int d = v - 32767; v = 32767 + (d & (d >> 31));
    d = v + 32768;     v = -32768 + (d & ~(d >> 31));
    int s = v >> 31;   int a = (v ^ s) - s;
    y[i] = (short)(a + v);
  }
}
int main(void) { kern(64); return 0; }
