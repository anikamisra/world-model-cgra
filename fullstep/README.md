# fullstep: a CGRA for DreamerV3's whole acting step (branch `jiyoon`)

The arrays on `main` accelerate the block-GRU (`dyngru`) and leave the rest of DreamerV3 on a host.
This directory designs an array that runs the **entire acting step**: observation in, action out
(encoder MLP, RSSM core, posterior sampling, actor and action sampling), for the size1m
walker-walk agent.

Milestone 1 (this commit): architecture spec, bit-exact fixed-point golden model, accuracy against
DreamerV3 under the bf16 criterion, and an analytical cycle/memory/energy model. RTL is next.

**Start here:** [`docs/ARCH.md`](docs/ARCH.md).

## Layout
```
fullstep/
├── docs/ARCH.md              architecture spec v0.1 (dataflow, units, descriptors, numerics, results, open decisions)
├── golden/
│   ├── model.py              the acting step as a list of layers; dimensions from the parameters
│   ├── dreamer_ref.py        DreamerV3's own Agent.policy (JAX, fp32 or bf16) with injected noise
│   ├── float_ref.py          NumPy float32 port of the same step (readable algorithm)
│   ├── fixed.py              bit-exact fixed-point step: what the RTL must match
│   ├── sfu.py                integer primitives and PWL tables (rsqrt, 2^-f, log2, Gaussian ICDF, fine tanh)
│   ├── noise.py              xorshift64 RNG and the exact float meaning of its words
│   └── params_io.py          parameters from a checkpoint (agent.pkl) or the provisional set
├── eval/
│   ├── accuracy.py           fixed vs fp32 with bf16 as the budget -> results/accuracy.*
│   ├── cycle_model.py        per-layer mapping, schedules, memory, energy -> results/cycles.*
│   └── baseline.py           CPU time of DreamerV3's acting step -> results/baseline.*
├── tests/                    pytest: SFU tables, epilogues, whole step vs float and vs DreamerV3
└── results/                  machine-written; never edit by hand
```
It reuses `golden/fixed.py` and `golden/tanh_table.py` from `main` (the GRU and its tanh table),
so the GRU part stays bit-exact with the existing golden model.

## Running
From the repository root, in the host venv of `main` (`requirements.lock`; DreamerV3 submodule at
`third_party/dreamerv3`):
```sh
source scripts/env.sh
$WMCGRA_VENV/bin/python -m pytest -q fullstep/tests                 # 30 tests, ~10 s
$WMCGRA_VENV/bin/python -m fullstep.eval.cycle_model                 # seconds
$WMCGRA_VENV/bin/python -m fullstep.eval.accuracy                    # ~1 min (2 episodes x 500 steps)
$WMCGRA_VENV/bin/python -m fullstep.eval.accuracy --ckpt LOGDIR/ckpt/<latest>/agent.pkl
$WMCGRA_VENV/bin/python -m fullstep.eval.baseline                    # CPU timing, ~1 min
```
`accuracy.py` without `--ckpt` uses provisional parameters (DreamerV3's initialization plus the
trained `_core` from `params/size1m_core_params.npz`); the numbers in `results/` are from that set
until a trained `agent.pkl` is available.

## Status
| | |
|---|---|
| float reference vs DreamerV3 | ≈ 1e-6 (same noise) |
| fixed point vs the bf16 criterion | all graded metrics pass (provisional parameters) |
| cycles per acting step, size1m 8×8 | 6,168 overlapped / 6,587 in-order (12.3 / 13.2 µs at 500 MHz) |
| RTL | not started (next milestone) |
