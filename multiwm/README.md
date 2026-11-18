# multiwm: one reconfigurable CGRA for heterogeneous world models

Working title: *A Reconfigurable CGRA for Heterogeneous World-Model Latent Dynamics and Imagination Rollouts*.

Research question: can one reconfigurable CGRA run GRU-based (DreamerV3) and MLP-based (TD-MPC2) world-model
dynamics efficiently, by exploiting their shared rollout structure (latent state reused step to step, the same
weights reused across steps and trajectories, independent trajectories that can run in parallel)?

Scope: forward execution only (acting and representative imagination / planning rollouts). No backpropagation,
optimizer or training on the CGRA; training runs on a GPU only to obtain weights and reference traces.

## Relation to `fullstep/`

`fullstep/` is the single-model stage (DreamerV3 acting step) and stays as it is. Its verified pieces are reused
by import, not copied:

| reused from `fullstep/` | what it is |
| --- | --- |
| `fullstep.golden.float_ref`, `fullstep.golden.fixed` | DreamerV3 acting step: float32 port and bit-exact fixed point |
| `fullstep.golden.params_io.load_export` | loader for the Great Lakes export (41 acting tensors) |
| `fullstep.eval.trace_check` | teacher-forced check against an fp32 trace, strict-bf16 pass rule |
| `fullstep/rtl/ws_*.sv`, `fullstep/tb/ws_block/` | weight-stationary GRU block (RTL, verification, synthesis) |

## Models

| | DreamerV3 | TD-MPC2 |
| --- | --- | --- |
| Code | `third_party/dreamerv3` @ e01491f | nicklashansen/tdmpc2 @ 332f19e |
| Weights | our run: dmc_walker_walk, size1m, seed 0, env step 1.1M (agent.pkl db3be8eb…) | official `dmcontrol/walker-walk-1.pt`, 5M (sha256 6b22a70c…) |
| Return (walker-walk) | 981 / 984 / 985 (fp32 rollout) | 986.8 (3-episode mean, evaluate.py) |
| Acting computation | one recurrent step per action (batch 1) | MPPI planning per action: 512 samples x 3 steps x 6 iterations |

## Layout (filled in as the work proceeds)

```
multiwm/
  README.md
  docs/        analysis and design notes (01_tdmpc2_workload.md, 02_comparison.md, ...)
  models/      per-model golden models (dreamerv3: thin adapter over fullstep.golden; tdmpc2: new)
  eval/        workload extraction, model comparison, trace checks
  results/     machine-written results
  rtl/, tb/    CGRA extensions and their testbenches (later)
  artifacts/   bundles from Great Lakes (git-ignored; see below)
```

## Artifacts

Weight and trace bundles stay out of git. Copy them into `multiwm/artifacts/` and check their sha256 against the
`.sha256` file that comes with each bundle. The DreamerV3 bundles from Step 3 are in `fullstep/artifacts/`.
