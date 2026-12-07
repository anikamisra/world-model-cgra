# Handoff: state of the project (updated 2026-12-07, Step 7)

For a new Claude Code session. The project now runs on the UMich ARC Lighthouse server (moved from the Mac on 2026-11-02). The authoritative documents:
- **The process:** `prompt.md` (outside the repo, next to it). The core rules are summarized below.
- **The spec:** `docs/RSSM_team_plan.md`, with approved changes in §10.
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
- **Results:**
  - Every number in a PR or the write-up comes from a file under `results/` written by a committed script.
  - `make verify-stepN` must pass from a fresh clone of `Chris` after `make setup`, using only committed inputs and CGRA-ME at `$CGRA_ME_ROOT`, with no training and no network.
- **Artifacts outside git:** venv, DreamerV3 logdirs and checkpoints, CGRA-ME builds. They go under `$WMCGRA_ARTIFACTS`, with their SHA256 recorded in `vectors/MANIFEST.md`. The curated vector set in git is capped at 25 MB, and any single file over 5 MB needs approval first.

## Status
- Steps 0 and 1: merged into `Chris` (PRs #1, #2), re-verified on Lighthouse in the Step 2 PR.
- Step 2: merged into `Chris` (PR #3).
- Step 3: merged into `Chris` (PR #4); its review approved changes 11–14 (§10).
- Step 4: merged into `Chris` (PR #5). Review: Step 5 updates the analytical model's configuration cost to the shared chain, synthesizes the array and controller with memories reported by size, and keeps `0_random_walk.npz` as the smoke vector.
- Step 5: merged into `Chris` (PR #6). Review: configuration memory reported as ROM bits; the CGRA quoted at its timing bound against CPU/GPU; Step 6 discusses cheaper configuration as future work.
- Step 6: merged into `Chris` (PR #7, with the final audit). Review: no upstream CGRA-ME issue, no `reproduce-full` run, keep the accumulator range guard (not an overflow-free `RND`), and add a slide deck for the team.
- Check-in deck: `docs/checkin_slides.html` (`scripts/make_checkin_slides.py`, reusing `make_slides.py`'s builders) for a 10-minute meeting with the professor; also checked by `make summaries-check`.
- Team hand-off: PR #12 merges `Chris` into `main`; teammates branch off `main` and follow the README (layout, setup, running, further work). All step and slides branches were merged and deleted (only `main` and `Chris` remain).
- After the plan: `docs/slides.html` and `docs/WRITEUP_CONCISE.md`, generated from `results/` by `scripts/make_slides.py` and `scripts/make_writeup_concise.py` (branch `slides`). Regenerate them whenever results change (`make slides writeup-concise`); `make verify-step6` checks them (PR #8 review), before its fresh-clone run. That run rewrites `results/step6/reproduce_fast.*`, which both quote, so commit the regenerated summaries with the run's record.
- Final audit (on `step-6-writeup`, PR #7): every step re-read against the spec. No committed result changed; latent bugs and doc errors fixed (WRITEUP Step 6, "Final audit"). New invariants enforced: the 32-bit accumulator range (`golden.fixed.check_hw_acc_range`), drain tails (`cgra/schedule.py check_drain_tails`, in `gen_rtl.py`), the host protocol (`tb/gru_block/run_protocol.py`, in `verify-step4`).
- Step 7 (branch `step-7-dynhid0-explore`, spec §10 change 15): a theoretical exploration from Jiyoon Han's `dynhid0-mapping` branch, moved to `explore/dynhid0/` with its behaviour unchanged. `dynhid0`'s kernels are mapped on the three arrays and each mapping is simulated against the native C (no golden model, no `gru_block` integration). `make verify-step7` re-runs the mapped rows; `reproduce-fast` runs it after `verify-step5`, `reproduce-full` re-runs the whole sweep. Jiyoon's `jiyoon` branch (`fullstep/`, `multiwm/`) is exploratory and out of scope (her call).

## Working on Lighthouse
- **SLURM:** the user's commands are in `~/Documents/lighthouse_cmds.md` (account and partition `ramanvr`).
  - Use **one node at a time**: no multi-node jobs, no job arrays, no second allocation while one runs.
  - The approved job size is 1 GPU, 16 CPUs, 64 GB.
  - Heavy work (builds, training, mapping, simulation) runs on a compute node.
  - `--output` must be on a shared filesystem (`$WMCGRA_SCRATCH/slurm/`). The login node can't see a compute node's `/tmp`.
  - Prefer `sbatch` for queued work. A queued `salloc` is cancelled if its process is killed.
- **Environment:** before any make target, `export WMCGRA_SCRATCH=/scratch/ramanvr_root/ramanvr/$USER/wmcgra WMCGRA_CONTAINER_MODULE=singularity/4.4.1` and `source scripts/cluster_env.sh`. It puts the venv, `$WMCGRA_ARTIFACTS`, the caches and TMPDIR on scratch, selects `WMCGRA_HW_RUNNER=singularity` and `WMCGRA_CUDA=1`, and loads the Singularity module. These Lighthouse values stay out of the committed scripts and the reproduction docs: only the user has access to Lighthouse, so README/WRITEUP describe generic machines (Docker, or Singularity/Apptainer with the reader's own SLURM account). `uv` is in `~/.local/bin`.
- **Hardware image:** there's no Docker and no `/etc/subuid`, so Singularity `--fakeroot` builds fail. `scripts/setup_hw.sh` builds `docker/Dockerfile` with rootless podman (single UID mapping) and converts it into a SIF; `scripts/hw.sh` runs it.
- **Home quota** is 80 GiB. The final DreamerV3 run (checkpoint and replay) is backed up in `~/world-model-cgra-backup/dmc_proprio_seed0/`, because scratch is purged when files go unused.
- **Gurobi:** the user's Academic WLS license is `~/gurobi.lic` (never print it); `scripts/hw.sh` mounts it at `/opt/gurobi/gurobi.lic`. The ILP mappers work but time out on the GRU kernels (`results/step3/attempts.md`).

## Facts learned (still valid)
- **DreamerV3 shims** (`workload/run_dreamer.py`): `MUJOCO_GL=disable`; for proprio configs, the `log/image` render returns a blank frame.
- **Checkpoints:** `LOGDIR/ckpt/<latest>/agent.pkl` is a plain pickle, `{'params': {...float32 numpy}, 'counters'}`, with keys such as `dyn/dyngru/kernel`.
  - DreamerV3 saves only every `run.save_every` (900 s) and not at the end, so the last checkpoint falls a little before `run.steps`.
  - The replay is saved as chunks in `LOGDIR/replay/*.npz` at checkpoint time.
- **Golden model:** `golden/` matches `RSSM._core` within 1e-5. `golden/host.py` and `golden/float_ref.py` accumulate matrix products in a fixed order. BLAS made the closed-loop numbers depend on the thread count and CPU (spec §10 change 8). Since the fix, the accuracy report is identical on the login node and the compute nodes.
- **Closed-loop accuracy is dominated by a few chaotic rollouts** (`results/step2/accuracy_ablation.md`), hence the median + 2⁻⁵ target of change 8.
- **CGRA-ME on x86 vs arm64:** ClusteredMapper's II=2 smoke mapping chose a different output pin. Regenerate and compare `mapping.csv` on one machine.
- **CGRA-ME kernel rules** (Step 0 `results/step0/cgrame_capabilities.md`, Step 3 WRITEUP "How it works"):
  - InstCombine-free pipeline; integer byte addresses; branch-free saturation; `v + (-c)`, never `v - c`;
  - only single-op loop-carried recurrences schedule (hence the running sums);
  - dummy first iteration and padded regions (no trip count, pipeline fill);
  - ClusteredMapper is not resource-aware: keep a kernel's simultaneous loads within the memory ports;
  - `gru` needs `cluster=false`; mapper options must be prefixed `<Mapper>.` or CGRA-ME ignores them.
- **ILPMapper:** run it with `enable_topological_order_mode=1`, which `cgra/cgra-me.patch` fixes to keep MuxExclusivity. The default mode can route a value through a loop detached from its source (a stale value: the Step 0 smoke's II 2 bug, WRITEUP Step 6).
- **One session at a time:** two Claude sessions on different login nodes once ran jobs on the same work directories (`$WMCGRA_ARTIFACTS/work/...`) at the same moment; both failed with "Stale file handle" / "Directory not empty". After resuming, check `sacct` (AllocNode) for jobs from another session before submitting.
- **Kernel testbench** (`tb/cgra_kernel/`): Verilator; don't-care bits must be 0 (1 breaks mappings); RAM writes gated on enable; configuration cells held at 0 during reset (`hold_config_in_reset`), else intermediate scan-chain states make Verilator abort with "Active region did not converge".
- **Hex files** for the RTL are deferred to Steps 4–5: block 0 only, written with `golden/npz2hex.py` from the committed vectors.
- **Accumulator headroom:** the generic kernels' `RND` adds 2^12 in 32 bits, so acc must stay ≤ 2^31 − 2^12 − 1 (not the full Q7.24 range). `npz2hex` and `native_check` refuse vectors beyond it; gru's `rsat16` is 33-bit.
- **Drain tails:** at II 1 a gate kernel's tail (8·II + 64 cycles of stores) runs about 20 bytes past its 256-byte scratch slot. Any schedule change must keep `check_drain_tails` passing (a later run rewrites the slot before anything reads it).
- **Placement** (`cgra/placement.py`, `results/step3/placement.*`): which PE, memory port and context each scheduled op uses, parsed from CGRA-ME's `mapping.dot` and `final.dot` in `$CGRAME_WORK` (so it needs the Step 3 work directories). On gru 4×4 ClusteredMapper puts only 1 of `gru_mac`'s 4 multiplies on a MAC PE's multiplier: it does not seek out the fused s + x·w.
- **Login node vs compute node:** `workload/accuracy_report.py` prints the CPU name, so regenerate committed Step 2 results on a compute node (the numbers are the same on both).
