# Step 7: dynhid0 on the same arrays (theoretical exploration)

Our kernel is the GRU block step (`dyngru`). Step 7 asks whether a second kernel of the sequence model maps
onto the same three arrays, unchanged, to show the design's potential beyond the GRU. The kernel is
`dyn/dynhid0`, the layer just before the GRU: per block, a dense layer of 256 inputs to 64 outputs, then
RMSNorm and SiLU. Its output is the GRU's input x of that block (spec §2).

This is an exploration, not a verified implementation:

- **Measured:** each kernel is compiled to a DFG, mapped with CGRA-ME 2.0.1 (ClusteredMapper, seed 10) on
  HyCUBE 4×4, HyCUBE 8×8 and gru 4×4 with main's architecture options, and simulated on the RTL CGRA-ME
  generates for that mapping (Verilator). The reference is the same C compiled natively, on random operands.
- **Composed:** the cycles of one block step are built by formula from those kernel runs, in the accounting
  of main's GRU step (`compose.py` checks that the formula reproduces main's measured GRU-step overhead).
- **Not done:** a fixed-point golden model of the layer, real agent data, an RTL run of the whole step
  through `rtl/gru_block.sv`, and the cross-block reduction. RMSNorm runs over all 8 blocks, so the host
  would compute the reciprocal RMS from the blocks' sums of squares between the second and third kernels.
  The dense kernel returns its sums on IO pins, which main's controller does not sample.

Results: `results/step7/dynhid0_map.md` (every mapping attempt) and `results/step7/dynhid0_step.md` (the
composed block step). Write-up: `docs/WRITEUP.md`, Step 7.

## Files

| File | What it is |
| --- | --- |
| `kernels/wm_mac<U>.c` | dense layer: U outputs per run share the input vector (written by `kernels/gen_mac.py`, U = 3..7) |
| `kernels/wm_pre.c` | sums + bias -> 16-bit pre-activations; sum and sum of squares on output pins |
| `kernels/wm_normact.c` | scale by the reciprocal RMS and the learned gain, then y · sigmoid(y) from a table (SiLU) |
| `kernels/wm_native.c`, `kernels/wm_kernel.h` | the same C compiled natively (the RTL tests' reference); the macros of `cgra/kernels/gru_kernel.h` |
| `jobs.yaml` | the kernels, the three arrays and every mapping attempt |
| `explore.py` | runs the jobs through `cgra/map.py`'s flow; a failed attempt is a row, not an error; `--check` re-runs the mapped rows |
| `run_tb.py`, `test_wm_kernel.py` | RTL test of one mapping (Verilator + cocotb) |
| `compose.py` | the composed block step from the mappings and `results/step5/` |

## Run

In the hardware container (CGRA-ME built, as for `make verify-step3`):

    make verify-step7                                   # the mapped rows again + the composition (minutes)
    scripts/hw.sh python3 explore/dynhid0/explore.py    # every job, rewrites results/step7/dynhid0_map.*
    .venv/bin/python explore/dynhid0/compose.py         # rewrites results/step7/dynhid0_step.*

`make reproduce-fast` runs `verify-step7` after `verify-step5`; `make reproduce-full` also re-runs every job.

Credit: the kernels, job file and composition come from Jiyoon Han's `dynhid0-mapping` branch, moved into
this layout with their behaviour unchanged.
