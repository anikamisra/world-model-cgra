// ATAX (PolyBench/C): y = A^T (A x). Small port of its second phase for CGRA-ME (Step 3 generic
// kernel set): for one row i, y[j] += A[i][j] * t with t = (A x)[i] loop-invariant, N = 64.
// Same conventions as cgra/kernels/ (integer byte addresses, 32-bit words). The row base and t are
// function arguments, so they reach the array as inputs.
#define N 64
#define A_ADDR 0x20000
#define Y_ADDR 0x30000
#define LD32(a) (*(volatile int *)(long)(a))
#define ST32(a, v) (*(volatile int *)(long)(a) = (v))

void atax_row(int row4, int t) {
  for (int j = 0; j < N; j++) {
    //DFGLoop: loop
    int o = j << 2;
    ST32(Y_ADDR + o, LD32(Y_ADDR + o) + LD32(A_ADDR + row4 + o) * t);
  }
}

int main(void) { atax_row(0, 3); return 0; }
