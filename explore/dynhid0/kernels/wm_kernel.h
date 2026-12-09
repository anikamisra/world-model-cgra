// Step 7 kernels (dyn/dynhid0: dense layer, RMSNorm, SiLU) in the C that CGRA-ME 2.0.1 can map.
// Same rules as cgra/kernels/gru_kernel.h, whose macros are reused: byte addresses, branch-free
// arithmetic (the PE has no select and no signed compare), every loop-carried value a single add.
// Differences from the GRU kernels:
//   * layer shapes are not compiled in: every base address is a kernel input (an IO pin), so one
//     bitstream serves every layer;
//   * reductions leave the loop as outputs (IO pins) instead of running sums in memory, so a MAC
//     costs one load per weight and no store. main's gru_block controller drives IO pins only, so
//     running these kernels in sequence would need a controller that also samples the pins when a run
//     ends (not built: Step 7 maps and simulates each kernel on its own);
//   * a run handles one group of outputs; its accumulators start at 0 (registers reset to 0).
// Fill and drain (results/step0/cgrame_capabilities.md, section 5): memory word 0 is 0, element 0
// of every input vector is a zero dummy and the vectors end in zeros, so iterations issued while
// the pipeline fills, issued twice, or issued after the end add nothing.
#ifndef WM_KERNEL_H
#define WM_KERNEL_H
#include "gru_kernel.h"

#endif
