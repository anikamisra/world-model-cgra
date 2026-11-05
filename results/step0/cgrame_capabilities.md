# CGRA-ME v2.0.1: capabilities and gaps for the GRU kernel (Step 0)

Sources:
- the local v2.0.1 tree, cited as `path:line` relative to `$CGRA_ME_ROOT`. Where the online docs differ, the source wins.
- the probes `results/step0/probes/*` written by `tb/cgrame_smoke/probes.py`.
- the end-to-end smoke run `results/step0/cgrame_smoke.{json,md}` written by `tb/cgrame_smoke/run_smoke.py`.

These findings drive Steps 3 and 4.

## 1. Build and run environment
- **Where it builds:** CGRA-ME builds and runs inside the `wmcgra-hw` container: Ubuntu 24.04, g++-12, LLVM/clang 14.0.6, CMake 3.28. `scripts/setup_cgrame.sh` copies the read-only source to `$WMCGRA_ARTIFACTS/cgra-me-<arch>`, applies `cgra/cgra-me.patch`, and builds it there. Tool versions are in `results/step0/env.txt`.
- **No native macOS build.** It would need source patches: `src/run/cgrame.cpp:221` reads `/proc/self/exe`, and `inc/CGRA/ClusteredMapper.h:30` includes the GCC-only `<bits/stdc++.h>`. Neither applies on Linux.
- **LLVM 14:** this is the version upstream's own Docker setup uses. The DFG pass registers with the new pass manager for LLVM ≥ 14 (`benchmarks/rules.mk:24-31`).
- **Gurobi:** Gurobi 13.0.3 is linked in (`cmake/FindGurobi.cmake`, patched to accept `libgurobi_c++.a`). A license is still needed at run time; see §3.

## 2. C kernel → DFG
- **Kernel location:** kernels live in `<dir>/<dir>.c`, and the Makefile includes `benchmarks/rules.mk`. The online docs' `../rules/DFG_from_source_code.mk` does not exist.
- **Loop tag:** the tag is `//DFGLoop: <tag>`, matched case-sensitively (`src/llvm-passes/LoopParser.py:31`). The docs' `//DFGLOOP:` does not match.
- **Flow:**
  1. `clang -O3 -fno-vectorize -fno-slp-vectorize -fno-unroll-loops -emit-llvm`
  2. `opt --load-pass-plugin llvm-pass-dfggen.so --passes=dfg-out`, which writes `graph_<tag>.dot`
- **Only the innermost loop is extracted** (`src/llvm-passes/DFGGeneration.cpp:305`). It must be a single basic block (`:311`). Values from outer loops become `input` ops, i.e. IO pins.
- **Loop control is stripped.** The branch and its compare are removed, so the array runs until the controller stops it (`doc/source/limitation.rst`).
- **`select` and intrinsics abort the pass.** `select` becomes `phi` or aborts (`DFGGeneration.cpp:209`), and any intrinsic aborts. clang 14 `-O3` turns branch-free clamp and abs code into exactly these (`probes/ir_probe.json`, key `O3`): a branch-free saturate becomes 2 `select`, and abs becomes `llvm.abs`.
- **Working route for Step 3:** compile with `-O0 -Xclang -disable-O0-optnone`, then run the InstCombine-free pipeline recorded in `probes/ir_probe.json` (`no_instcombine_pipeline`). Branch-free saturate and abs then stay as add/sub/and/xor/ashr. The DFG pass accepts a loop with both and emits only supported ops (`probes/ir_probe.json`, `clamp_loop_dfg`).

## 3. Mappers
- **Registered mappers** (`probes/cgrame_lists.txt`): `BothSmallTimeThenHeurFullTime` (the default), `ILPMapper`, `ILPHeuristicMapper` and `ClusteredMapper`. **There is no AnnealMapper**; annealing exists only inside ClusteredMapper.
- **Gurobi:**
  - `ClusteredMapper` needs no ILP solver. Its seed defaults to 10 (`src/core/ClusteredMapper.cpp:40`), and the same inputs give the same mapping.
  - `ILPMapper`, `ILPHeuristicMapper` and the default composite mapper need Gurobi. The composite mapper races two mappers in threads, so it is not deterministic.
  - Inside a container, Gurobi needs an Academic **WLS** license, mounted from `~/gurobi.lic` (mounted since Step 3; without one the ILP rows of the smoke run are skipped).
- **ILPMapper's two modes are both incomplete (found in Step 6; `cgrame_smoke.md`):**
  - **Default mode** omits the TopologicalOrdering/EdgeUsage constraints (`src/core/ILPMapper.cpp`, the filter over constraint groups). A value's route can then contain a loop detached from its source. In the smoke run at II = 2, the loop index reached one address chain through a register-file output in a cycle where it holds the previous iteration's value, so the kernel summed a[k]*b[k-1].
  - **Topological-order mode** (`ILPMapper.enable_topological_order_mode=1`) adds those constraints but drops MuxExclusivity, so a multiplexer can be driven from several inputs, which `--gen-testbench` rejects ("Multiplexer must only have one input").
  - **Fix:** `cgra/cgra-me.patch` keeps MuxExclusivity in topological-order mode, and the project runs ILPMapper in that mode. Both smoke mappings then pass.
- **Required options:** ClusteredMapper needs `--arch-opts "rows=.. cols=.."`.

## 4. Operations
- **What the ADRES PE supports:** ADD, SUB, MUL, AND, OR, XOR, SHL, ASHR, LSHR and ICMP (`probes/cgrame_lists.txt`; `src/modules/AdresPE.cpp`). LOAD and STORE go through memory ports, and CONST through per-PE constant units. The datapath is 32 bits.
- **ICMP** is generated as `a == b` (equality only). There is **no signed compare and no select** in normal PEs. Those exist only in hand-written predicated DFGs (`pred=1`).
- **ASHR bug, fixed:** CGRA-ME's ASHR was a logical shift (`a >>> b` on unsigned ports). `cgra/cgra-me.patch` emits `$signed(a) >>> b`. `probes/ashr_probe.json` simulates both versions: −100 >>> 3 gives 536870899 unpatched and −13 patched, with all cases correct after the patch.
- **Consequence for the GRU kernel:** saturation, abs and the tanh-index clamp must be branch-free arithmetic (add, sub, and, xor, ashr), compiled with the InstCombine-free pipeline above.
- **Memory:**
  - Loads and stores use byte addresses (`idx*sizeof + base`) and run through external RAM ports (`mem_<r>_mem_unit_{addr_to_ram,data_in_to_ram,data_out_from_ram,w_rq_to_ram}`), with data returned one cycle later.
  - Sign extensions are dropped, so the RAM must return sign-extended 16-bit words.
  - On ADRES, each row has one memory port.

## 5. Loop-carried values and the fill transient
- **PHIs become back edges** and their initial values are dropped; registers start at 0 (`src/run/cgrame.cpp:397-398`; `limitation.rst`). Accumulators therefore start at 0, and a bias must be added after the loop.
- **Fill transient (measured, `cgrame_smoke.json` `fill_transient`):** while the pipeline fills, the loads run before their address registers hold a computed address. They read word 0 (the registers' reset value), and its square enters the sum; iteration 0 can also be issued twice.
  - At II = 1 the first steady-state output holds iteration 0 twice plus two products of word 0; at II = 2, once each (ClusteredMapper rows).
  - Steady state is exact: the output advances by `a[k]*b[k]` every II cycles for every checked iteration.
  - Correction (Step 6): this section first reported only "iteration 0 counted twice". The smoke harness's RAM then accepted the memory ports' write requests while the bitstream shifted in, and those stray writes zeroed word 0. It now accepts writes only while the array runs (spec §10 change 14).
- **Design rule for Step 3:** pad the iteration space so that iterations at the start and end contribute nothing. For example:
  - give x zero entries at the padded indices, so extra MAC iterations add 0;
  - send stores of padded iterations to dummy words.

  This also makes the result insensitive to exactly when the controller stops the array, since CGRA-ME has no trip count in hardware.

## 6. II and multi-context
- `-i/--II` sets both the modulo-schedule II and the number of configuration contexts. Each config cell holds one word per context, selected by a context counter.
- The Verilog must be generated with the same `-i`, architecture and options as the mapping.
- Measured bitstream length for `adres` 4×4 in `cgrame_smoke.json`: II = 2 needs twice the bits of II = 1.

## 7. Adding an operation or a PE
- **New architecture:** add `src/archs/X.cpp` (picked up automatically) and call `registerGenerator("x", …)` in the `UserArchs` constructor (`inc/CGRA/user-inc/UserArchs.h:54-63`). ClusteredMapper also needs `src/sched/<id>_supported_ops.dot`. We ship these as `cgra/archs/*` and `cgra/sched/*`, which `setup_cgrame.sh` copies in.
- **New PE:** subclass `Module`. A PE composed only of existing modules (FuncUnits, muxes, registers, constants, memory ports) gets its mapping model, bitstream fields and Verilog automatically. **This is how the specialized PE (a MUL→ADD chain) can be built without a new opcode.**
- **New 2-input op:** touches the OpCode enum (`inc/CGRA/OpGraph.h`), the DOT names (`src/core/OpGraph.cpp`), the Verilog (`FuncUnit::all_modes`, `src/core/ModuleFuncUnit.cpp:17-37`), the PE op list, the DFG pass tables and `supported_ops.dot`.
- **3-input op:** needs a new `Module` with `createMRRG`, `getBitConfig` and Verilog generation.

## 8. Verilog, configuration and simulation
- **Array Verilog:** `cgrame --gen-verilog <dir>` writes `cgrame.v` (top module `cgra_U0`), then exits without mapping. The ports are:
  - `Config_Clock/Reset` and `ConfigIn/ConfigOut`: **a serial scan chain**
  - `CGRA_Clock/Reset/Enable`
  - IO pins `io_*_IOPin_bidir_{in,out}`
  - memory ports
- **Configurator:** `cgrame ... -l mapping.dot --gen-testbench` writes `testbench.v`, which contains only `CGRA_configurator`, a ROM that shifts the bitstream out 1 bit per clock.
  - There is no RAM model, no stimulus and no checker. Upstream's harnesses are hand-written for ModelSim.
  - Within a multi-bit cell, the first bit shifted becomes the LSB. The chain must receive exactly `TOTAL_NUM_BITS` bits; our harness gates the chain clock for that (`tb/cgrame_smoke/smoke_top.sv`).
- **Don't-care bits:** the configurator writes don't-care configuration bits as `1'bx` (count per mapping in `cgrame_smoke.json`). A physical bitstream must hold concrete values. The smoke run pins them to 0 and, separately, to 1; both pass on Verilator, so the result does not depend on them.
- **Writes during configuration:** the memory ports' write requests are configuration bits, so they toggle while the bitstream shifts in. A RAM behind the array must accept writes only while the array runs (spec §10 change 14; `smoke_top.sv`).
- **Simulator:** Verilator 5.020 through cocotb 1.9.2 is the required simulator.
  - Icarus 12 passes the raw 4-state bitstream at II = 1.
  - At II = 2 it propagates X from don't-care bits, and with don't-care bits pinned it can hang on combinational loops through unused routing. Its results are therefore informational only (`cgrame_smoke.md`).
- **No functional simulator:** CGRA-ME has no C++ functional simulator, so the generated Verilog is the only way to simulate.

## 9. What this means for Steps 3–4
- **Kernel structure:** split the kernel into `gru_mac` (innermost loop over i, three accumulators) and `gru_gate` (loop over j). Each is mapped separately and loaded through the scan chain by `gru_block`'s FSM.
- **Fill and drain:** use zero-padded iteration spaces so that fill and drain iterations are harmless.
- **Integer arithmetic only:** everything compiles to add/sub/mul/and/xor/shift/load/store via the InstCombine-free pipeline. Bias is added after accumulation.
- **Simulation:** Verilator is the simulator of record, with don't-care bits pinned to a fixed value.
