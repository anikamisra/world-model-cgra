# Handoff: moving the project to the Linux GPU server (2026-11-02)

This note is for a new Claude Code session on the Linux server. It picks up where the Mac session stopped. The authoritative documents:
- **The process:** `prompt.md` (outside the repo; copy it to the server). The core rules are summarized below.
- **The spec:** `docs/RSSM_team_plan.md`.
- **Per-step write-up:** `docs/WRITEUP.md`.

## Process rules (from prompt.md)
- **One PR per step.**
  - Branch `step-N-<name>` from an up-to-date `Chris`, then `make verify-stepN`, the WRITEUP section, and a PR into `Chris`.
  - The PR body has: Summary, What changed, How to verify, Results (every number with its `results/` file), Deviations from the spec, Open questions.
  - Then **stop and wait** for the user to merge.
  - Never merge, push to `Chris`, force-push, or delete branches.
- **Ask first** before:
  - any install;
  - any job longer than 30 minutes (give an estimate from a short trial);
  - changes outside the repo, including dotfiles;
  - changing a frozen spec decision (§3), and only after a trigger fires, with data.

  Approved spec changes go in `docs/RSSM_team_plan.md` §10 in the same PR.
- **Cluster:** use one compute node at a time. The SLURM commands are in `~/Documents/lighthouse_cmds.md` on the server; see "Server setup", item 1.
- **Results:**
  - Every number in a PR or the write-up comes from a file under `results/` written by a committed script.
  - `make verify-stepN` must pass from a fresh clone of `Chris` after `make setup`, using only committed inputs and CGRA-ME at `$CGRA_ME_ROOT`, with no training and no network.
- **Artifacts outside git:** venv, DreamerV3 logdirs and checkpoints, CGRA-ME builds. They go under `$WMCGRA_ARTIFACTS`, with their SHA256 recorded in `vectors/MANIFEST.md`. The curated vector set in git is capped at 25 MB, and any single file over 5 MB needs approval first.

## Decisions already made by the user
- Steps 0 and 1 are merged into `Chris` (PRs #1 and #2).
- **Paths:** `CGRA_ME_ROOT` defaults to `../cgra-me-release-v2.0.1` next to the repo. CGRA-ME is never modified in place: `scripts/setup_cgrame.sh` copies it into `$WMCGRA_ARTIFACTS/cgra-me-<arch>` and applies `cgra/cgra-me.patch`.
- **Hardware toolchain:** LLVM 14, Verilator, Icarus, Yosys, cocotb and Gurobi run in the `wmcgra-hw` container (`docker/Dockerfile`, run through `scripts/hw.sh`). The project must run on Linux too.
- **Gurobi:** installed in the image. ILPMapper rows are checked only when an Academic WLS license is mounted (`~/gurobi.lic`).
- **ASHR fix:** the fix in `cgra/cgra-me.patch` applies to both arrays; the generic architecture is otherwise unmodified.
- **New, 2026-11-02: move everything to the server** (2× Xeon 8468, 8× H100, Linux, 10 GB home, large scratch).
  - Record this in spec §10 in the Step 2 PR.
  - The GPU baseline becomes CUDA (H100) instead of MPS, labelled as such. Ask the user whether to also keep the M5 CPU/MPS numbers by running `workload/baseline_timing.py` once on the Mac.
  - Steps 0–1 must be re-verified on the server.

## Server setup: things to check first (read-only)
1. **Scheduler (Lighthouse, SLURM):**
   - The user's SLURM commands for getting onto the compute nodes are in `~/Documents/lighthouse_cmds.md` on the server. That file is outside the repo. Read it before submitting anything, and use those commands, account and partition rather than guessing. If the file isn't there, ask the user.
   - **Use only one node at a time.** Never hold or request more than one node at once: no multi-node jobs, no job arrays or parallel `sbatch` submissions that spread across nodes, and no second allocation while one is running. To parallelize, use the cores and GPUs inside that one node.
   - Long or heavy jobs (training, the CGRA-ME build, mapping, simulation) must run on the compute node, not the login node.
2. **Containers:** check Docker, Apptainer/Singularity, and fakeroot.
   - HPC clusters usually lack Docker.
   - Options: an Apptainer image built from `docker/Dockerfile`'s recipe (`.def` file, `--fakeroot`); or a micromamba environment on scratch with LLVM 14, Verilator 5.x, Icarus, Yosys, cmake and g++. CGRA-ME builds natively on Linux.
   - Either way, `scripts/hw.sh` needs a runner switch (docker | apptainer | native), and `setup_cgrame.sh` already runs fine natively given `/cgra-me-src` and `/work` style paths. Parameterize those.
   - **Ask the user before installing anything.**
3. **Space:** home is 10 GB. Put everything heavy on scratch:
   - the repo clone and `.venv`
   - `WMCGRA_ARTIFACTS`
   - `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR`, `XDG_CACHE_HOME`, `TMPDIR`
   - `APPTAINER_CACHEDIR` / `APPTAINER_TMPDIR`

   Suggest an env file the user sources rather than editing dotfiles. Check the scratch purge policy and back up the final checkpoint.
4. **CGRA-ME source:** it is not in git. The user must copy `cgra-me-release-v2.0.1/` (17 MB) next to the repo, or set `CGRA_ME_ROOT`.
5. **Network and CUDA:** check internet access on compute nodes (pip, Gurobi WLS) and the CUDA driver (`nvidia-smi`). JAX for the pinned DreamerV3 on GPU means `jax[cuda12]==0.4.33` (what upstream pins). Add a separate CUDA requirements file; `requirements.lock` is the CPU lock.
6. **Gurobi:** inside a container it needs the Academic WLS license.

## Step 2 status (branch `step-2-workload`, work in progress, no PR yet)
**Done and committed on the branch:**
- `workload/train.sh`: dmc_proprio with run.steps capped, `--seed 0`. It is CPU-only (`--jax.platform cpu`); for the server, make the platform a parameter, e.g. `cuda`.
- `workload/trial_summary.py` → `results/step2/train_trial.{json,md}`: the M5 CPU trial gave float32 at 5.0 env steps/s and bf16 at 2.94. **Redo the trial on the server** for both dtypes and on the GPU, then ask the user for the training budget with a time estimate.
- `workload/export_params.py`: checkpoint → `params/size1m_core_params.npz`, recording SHA256, step, commit and task. Tested only against a step-0 checkpoint.
- `workload/directed_vectors.py`: 8 directed cases → `vectors/size1m/directed/` (committed, 1.1 MB). All keep the accumulator below 128.
- `workload/dump_vectors.py`: **written but not yet run** against a trained checkpoint.
  - It builds DreamerV3's own Agent (float32, CPU, precompile and profiler off), loads the checkpoint, and replays episodes from `LOGDIR/replay` through encoder + `RSSM.observe` one step at a time, as acting does.
  - It writes `observe` files (T=1) at random steps, and `imagine` files (T=15) from posterior starts with the trained policy.
  - Wrappers record the inputs and output of `RSSM._core`, plus the `dyngru` input x and output pre.
  - It needs the replay chunks, which are saved at checkpoint time.
- `workload/vectorlib.py`, `workload/range_summary.py` → `results/step2/range_summary.{json,md}`; the summary is not yet run on real data.

**Still to do:**
- `workload/accuracy_report.py` → `results/step2/accuracy.{json,md}`:
  - (a) `float_ref` reproduces the dumped pre and h_out, and `host_f32` reproduces x, within 1e-5;
  - (b) fixed vs float, one step ≤ 2⁻⁹; 15-step closed loop (`golden.fixed.rollout_fx`) ≤ 2⁻⁶.
- `workload/baseline_timing.py` → `results/step2/baseline.{json,md}`:
  - µs per block step and per full `_core`, at batch 1 and 1,024, median of ≥100 runs after warm-up;
  - JAX jit CPU float32 and the GPU. A PyTorch port for the GPU is needed for MPS; with CUDA, JAX itself can do the GPU timing. Label the platform clearly.
- `vectors/MANIFEST.md`: SHA256 of every vector file, counts and seeds, plus the checkpoint SHA256 and artifact paths. Add a check script for `verify-step2`.
- **Vector budget:** each §3.3 file carries its own W and b (0.4 MB in float32), so roughly 20 imagine + 10 observe + 8 directed files fit within 25 MB. Plan 7 proposed shared weights instead. Since §3.3 is a frozen decision, keep the per-file W and b unless the user approves a change. Defer the hex files to Steps 4–5: block 0 only, regenerated with `golden/npz2hex.py`.
- **Makefile `verify-step2`** (committed data only):
  - the manifest hashes match;
  - check (a) passes;
  - the range summary is within all triggers (if one fires, stop and ask);
  - the accuracy targets are met;
  - the baseline script runs.
- **Training curve:** `results/step2/train_curve.{csv,png}` from `scores.jsonl`, labelled as training-episode returns.

## Facts learned on the Mac (still valid on Linux)
- **DreamerV3 needs two shims, both in `workload/run_dreamer.py`:**
  - `MUJOCO_GL=disable`;
  - for proprio configs, the `log/image` render stubbed with a blank frame.
- **Checkpoints:** `LOGDIR/ckpt/<latest>/agent.pkl` is a plain pickle, `{'params': {...float32 numpy}, 'counters'}`, with keys `dyn/dyngru/kernel` etc. Only the latest checkpoint is kept.
- **Replay** is saved as chunks in `LOGDIR/replay/*.npz` (embodied `Chunk.load`) when a checkpoint is saved (`run.save_every`, 900 s).
- **Golden model:** `golden/` (Step 1) has `host.core_step`, `fixed.kernel_fx` and `fixed.rollout_fx`. It matches the real `RSSM._core` to 1.5e-7.
- **Step 3 findings** (`results/step0/cgrame_capabilities.md`):
  - compile kernels with the InstCombine-free pipeline;
  - use branch-free saturation;
  - zero-pad iteration spaces to absorb the pipeline-fill transient;
  - Verilator is the simulator of record, with don't-care bits pinned to 0 (or 1).
