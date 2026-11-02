# DreamerV3 RSSM GRU step on a CGRA: write-up

Living document. Each step's PR adds or updates its own section. The spec is `docs/RSSM_team_plan.md`, and every number below comes from a file under `results/`.

- **Overview:** to be completed in Step 6.
- Step 0: Environment, scaffolding, toolchain proof
- Step 1: Golden model and numerics (pending)
- Step 2: Workload, vectors, accuracy report, baselines (pending)
- Step 3: CGRA kernels and mapping (pending)
- Step 4: RTL integration (pending)
- Step 5: Verification and evaluation (pending)
- Step 6: Write-up and one-command reproduction (pending)

---

## Step 0: Environment, scaffolding, toolchain proof

### What and why
Before writing project code, Step 0 proves that every tool the project needs runs on this machine. It covers DreamerV3 training on CPU, CGRA-ME turning a C loop into a mapped CGRA configuration, and the CGRA-ME-generated Verilog simulating correctly. It also records what CGRA-ME can and cannot do for our kernel (`results/step0/cgrame_capabilities.md`), which shapes Steps 3–4.

### Environment design
The project runs on macOS (Apple Silicon) and Linux, in two layers:

| Layer | Contents | Set up by |
| --- | --- | --- |
| Host, native | Python 3.11 `.venv`: DreamerV3 @ e01491f with CPU JAX 0.4.33, dm_control/mujoco, torch (MPS on a Mac), golden model, workload scripts | `scripts/setup_python.sh` from `requirements.lock` |
| `wmcgra-hw` Docker image (linux/arm64 on the Mac) | CGRA-ME v2.0.1 build, LLVM/clang 14, g++-12, Verilator, Icarus, Yosys, cocotb, Gurobi | `scripts/setup_docker.sh`, `scripts/setup_cgrame.sh`; commands run through `scripts/hw.sh` |

- **CGRA-ME source:** read-only at `$CGRA_ME_ROOT`, which defaults to `../cgra-me-release-v2.0.1`. It is copied into `$WMCGRA_ARTIFACTS/cgra-me-<arch>` (default `~/world-model-cgra-artifacts`), patched there with `cgra/cgra-me.patch`, and built there.
- **What the patch does:**
  1. It fixes CGRA-ME's ASHR Verilog, which was a logical shift.
  2. It lets CMake find current Gurobi libraries.
- **Tool versions and architectures:** see `results/step0/env.txt`.

### Files added
| Path | Purpose |
| --- | --- |
| `Makefile` | `setup`, `check-env`, `verify-step0` … `verify-step6` (later steps are stubs) |
| `requirements.in`, `requirements.lock` | Host Python pins (universal lock for macOS and Linux) |
| `third_party/dreamerv3` | DreamerV3 submodule pinned to e01491f (never edited) |
| `docker/Dockerfile`, `docker/requirements-hw.txt`, `docker/entrypoint.sh` | Hardware-toolchain image |
| `scripts/env.sh`, `hw.sh`, `setup_python.sh`, `setup_docker.sh`, `setup_cgrame.sh`, `check_env.sh` | Setup and environment checks |
| `scripts/dreamer_smoke.py`, `scripts/timeit.py` | DreamerV3 smoke run; wall-time recorder for `make` targets |
| `workload/run_dreamer.py` | DreamerV3 launcher with two portability shims (below) |
| `cgra/cgra-me.patch` | Changes applied to the CGRA-ME copy |
| `tb/cgrame_smoke/` | Smoke harness (`smoke_top.sv`, `test_cgrame_smoke.py`, `run_smoke.py`) and capability probes (`probes.py`, `probe_src/`) |
| `docs/RSSM_team_plan.md` | The spec, with approved changes in its §10 |
| `results/step0/` | `env.txt`, `dreamer_smoke.{json,md}`, `cgrame_smoke.{json,md}`, `cgrame_capabilities.md`, `probes/` |

### How it works
**DreamerV3 smoke run** (`scripts/dreamer_smoke.py`):
- It trains the pinned DreamerV3 with `--configs dmc_proprio debug --jax.platform cpu --jax.compute_dtype float32 --run.steps 20000`.
- It then checks that:
  1. the process exits 0 within 600 s;
  2. a checkpoint is written;
  3. `metrics.jsonl` contains training losses and episode scores.
- `workload/run_dreamer.py` applies two shims by monkeypatching, without editing `third_party/`:
  - It sets `MUJOCO_GL=disable`. Otherwise DreamerV3 picks EGL, which macOS doesn't have.
  - For proprioceptive-only configs, it returns a blank frame for the logging-only `log/image` key instead of rendering. Agents drop `log/*` keys, so the model never sees it.

**CGRA-ME smoke run** (`tb/cgrame_smoke/run_smoke.py`, inside the container):
1. CGRA-ME's bundled `microbench/mac` (`sum += a[i]*b[i]`) goes through CGRA-ME's own C→DFG flow.
2. It is mapped onto the built-in `adres` 4×4 at II = 1 and II = 2.
3. `--gen-verilog` produces the array and `--gen-testbench` produces the bitstream configurator.
4. `smoke_top.sv` wires the array to that configurator and to a RAM.
5. The cocotb test shifts the bitstream into the scan chain, runs the array, and checks that the output pin advances by exactly `a[k]*b[k]` every II cycles after a fixed latency.

Verilator is the required simulator. It runs twice, with CGRA-ME's don't-care configuration bits pinned to 0 and then to 1. Icarus also runs on the raw 4-state bitstream, for information only.

**Capability probes** (`tb/cgrame_smoke/probes.py`) record:
- the mapper and architecture lists;
- what clang 14 does to branch-free clamp/abs code;
- a check that the DFG pass accepts that code under an InstCombine-free pipeline;
- a before/after simulation of the ASHR fix.

### Results
DreamerV3 smoke (`results/step0/dreamer_smoke.md`):

| Check | Result |
| --- | --- |
| Exit code 0 in under 600 s, checkpoint saved, losses and scores logged | PASS (wall time and step counts in `results/step0/dreamer_smoke.json`) |

CGRA-ME smoke (`results/step0/cgrame_smoke.md`): `mac` on `adres` 4×4 with ClusteredMapper.

| II | Mapped | Verilator, don't-care=0 | Verilator, don't-care=1 | Icarus, raw X (info) |
| --- | --- | --- | --- | --- |
| 1 | yes | PASS | PASS | PASS |
| 2 | yes | PASS | PASS | FAIL (X-pessimism from don't-care bits) |

Bitstream lengths, latencies and mapping times are in `results/step0/cgrame_smoke.json`. ILPMapper rows are skipped until a Gurobi license is mounted.

**Key CGRA-ME findings** (details and source references in `results/step0/cgrame_capabilities.md`):
- **Missing ops:** no signed compare and no select in standard PEs. clang `-O3` turns branch-free saturation into `select`/`llvm.abs`, which CGRA-ME rejects, so Step 3 uses an InstCombine-free pipeline (`results/step0/probes/ir_probe.json`).
- **ASHR bug:** CGRA-ME's ASHR is a logical shift, which our patch fixes (`results/step0/probes/ashr_probe.json`).
- **Loop structure:** only innermost single-block loops are mapped, and loop-carried registers start at 0.
- **Fill transient:** pipeline fill can repeat an iteration. Step 3 kernels therefore use zero-padded iteration spaces.

### Rerun from a fresh clone
```sh
git clone -b Chris https://github.com/anikamisra/world-model-cgra.git && cd world-model-cgra
# macOS: brew install uv colima docker docker-buildx
#        colima start --vm-type vz --arch aarch64 --cpu 6 --memory 8 --disk 60 --mount ~:w
make setup          # venv, wmcgra-hw image, CGRA-ME build
make verify-step0
```
Expected output ends with `verify-step0: PASS`. Wall times of both targets, measured in a fresh clone on the M5, are in `results/step0/runtime.json`. In that run the `wmcgra-hw` image already existed. A first-time image build also downloads the Ubuntu packages and the Gurobi tarball; the image size is listed in `results/step0/env.txt`.

### Pass criteria
- `check_env.sh` passes, on the host and in the container.
- JAX lists a CPU device.
- The DreamerV3 smoke run passes all checks.
- The CGRA-ME probes pass: the DFG pass accepts the branch-free loop, and the patched ASHR is correct.
- The CGRA-ME smoke run passes on every required Verilator run.

### Deviations from the spec
These are recorded in `docs/RSSM_team_plan.md` §10.
- **Hardware toolchain in Docker:** it runs in the `wmcgra-hw` image instead of Homebrew, so the project also runs on Linux.
- **CGRA-ME location:** `CGRA_ME_ROOT` defaults to the folder next to the repo.
- **Testbench check:** "the testbench passes" means our cocotb harness around CGRA-ME's generated configurator. CGRA-ME doesn't generate a self-checking testbench.
- **ILPMapper:** not exercised yet; it needs a Gurobi WLS license to be mounted.
