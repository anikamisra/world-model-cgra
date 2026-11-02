// Step 0 IR probe: does clang 14 -O3 turn branch-free clamp/abs into select / llvm.abs?
int sat16_branchfree(int v) {             // clamp to [-32768, 32767] without compare/select
  int hi = 32767, lo = -32768;
  int d = v - hi; v = hi + (d & (d >> 31));  // min(v, hi)
  d = v - lo;     v = lo + (d & ~(d >> 31)); // max(v, lo)
  return v;
}
int abs_branchfree(int x) { int s = x >> 31; return (x ^ s) - s; }
int sat16_ternary(int v) { return v > 32767 ? 32767 : (v < -32768 ? -32768 : v); }
int min_ternary(int a, int b) { return a < b ? a : b; }
