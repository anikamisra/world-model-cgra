# world-model-cgra: DreamerV3 RSSM GRU step on a CGRA.
# Run from the repo root. See docs/WRITEUP.md for what each step does.
#   make setup          host venv + hardware container + CGRA-ME build (needs network once)
#   Linux without Docker (Singularity/Apptainer): source scripts/cluster_env.sh first (see README).
#   make verify-stepN   checks for step N (no network, no training)
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
PY := $(or $(WMCGRA_VENV),.venv)/bin/python
HW := scripts/hw.sh

.PHONY: setup _setup _verify-step0 _verify-step1 _verify-step2 _verify-step3 _verify-step4 _verify-step5 _verify-step6 _verify-step7 submodules setup-python setup-hw setup-cgrame setup-pdk check-env test \
        verify-step0 verify-step1 verify-step2 verify-step3 verify-step4 verify-step5 verify-step6 verify-step7 \
        reproduce-fast reproduce-full slides writeup-concise summaries-check

# Wall times of setup and verify targets are recorded in results/stepN/runtime.json.
TIMEIT = python3 scripts/timeit.py

setup:
	$(TIMEIT) results/step0/runtime.json setup -- $(MAKE) --no-print-directory _setup

_setup: submodules setup-python setup-hw setup-cgrame setup-pdk

submodules:
	git submodule update --init --recursive

setup-python:
	scripts/setup_python.sh

# Hardware-toolchain image: Docker image or Singularity OCI-SIF (WMCGRA_HW_RUNNER).
setup-hw:
	scripts/setup_hw.sh

setup-cgrame: setup-hw
	$(HW) scripts/setup_cgrame.sh

# Standard-cell library for the Step 5 synthesis (Nangate45 liberty, pinned and SHA256-checked).
setup-pdk:
	scripts/setup_pdk.sh

# Tool inventory (host and container). Home directory is abbreviated to ~ in the saved copy.
check-env:
	@mkdir -p results/step0
	scripts/check_env.sh | sed "s#$$HOME#~#g" | tee results/step0/env.txt

test:
	$(PY) -m pytest -q golden/tests

# ---- Step 0: environment, scaffolding, toolchain proof ----
verify-step0:
	$(TIMEIT) results/step0/runtime.json verify-step0 -- $(MAKE) --no-print-directory _verify-step0

_verify-step0: check-env
	$(PY) -c "import jax; d = jax.devices('cpu'); print('JAX CPU devices:', d); assert d"
	$(PY) scripts/dreamer_smoke.py
	$(HW) python3 tb/cgrame_smoke/probes.py
	$(HW) python3 tb/cgrame_smoke/run_smoke.py
	@echo "verify-step0: PASS"

# ---- Step 1: golden model and numerics ----
verify-step1:
	$(TIMEIT) results/step1/runtime.json verify-step1 -- $(MAKE) --no-print-directory _verify-step1

_verify-step1:
	@mkdir -p results/step1
	$(PY) params/gen_params.py --check
	$(PY) -m pytest -q -p no:cacheprovider golden/tests | sed -E 's/ in [0-9.]+s//' | tee results/step1/tests.txt
	$(PY) -m golden.numerics
	@echo "verify-step1: PASS"

# ---- Step 2: workload, vectors, accuracy report, baselines (committed data only) ----
verify-step2:
	$(TIMEIT) results/step2/runtime.json verify-step2 -- $(MAKE) --no-print-directory _verify-step2

_verify-step2:
	$(PY) workload/manifest.py check
	$(PY) workload/range_summary.py
	$(PY) workload/accuracy_report.py
	@# The baseline must run; its numbers are reported, not asserted, so it writes to a temp dir.
	tmp=$$(mktemp -d) && $(PY) workload/baseline_timing.py --runs 100 --out-dir "$$tmp" && rm -rf "$$tmp"
	@echo "verify-step2: PASS"

# ---- Step 3: CGRA kernels and mapping (CGRA-ME; needs the build from make setup-cgrame) ----
verify-step3:
	$(TIMEIT) results/step3/runtime.json verify-step3 -- $(MAKE) --no-print-directory _verify-step3

_verify-step3:
	$(PY) params/gen_params.py --check
	$(PY) cgra/ops/gen_ops.py --check
	$(PY) cgra/ops/gen_sched.py --check
	$(HW) python3 cgra/native_check.py
	$(HW) python3 tb/ops/check_ops.py
	@# Every listed mapping is regenerated: it maps, its testbench passes, and mapping.csv and the
	@# DFGs match the committed ones (map time ignored). Wall time: results/step3/runtime.json.
	$(HW) python3 cgra/map.py --check
	@# Where each scheduled kernel's ops run (results/step3/placement.*, read by the slides).
	$(HW) python3 cgra/placement.py --check
	$(PY) eval/analytical_model.py
	@# The model is a function of the committed mappings, schedules and Step 4 chain lengths.
	git diff --exit-code -- results/step3/analytical.json
	@echo "verify-step3: PASS"

# ---- Step 4: RTL integration (gru_block on each array; needs the build from make setup-cgrame) ----
verify-step4:
	$(TIMEIT) results/step4/runtime.json verify-step4 -- $(MAKE) --no-print-directory _verify-step4

_verify-step4:
	$(PY) params/gen_params.py --check
	@# rtl/generated/ is what rtl/gen_rtl.py writes from the listed mappings (re-maps every scheduled kernel).
	$(HW) python3 rtl/gen_rtl.py --check $(GEN_RTL_CHECK_ARGS)
	$(HW) python3 rtl/lint.py
	@# Every scheduled kernel's Step 3 testbench on the shared array, with its re-packed bitstream.
	$(HW) python3 rtl/check_shared_array.py
	$(HW) python3 tb/gru_block/run_smoke.py
	@# Host-protocol edge cases (spec §3.4): start and writes while busy, done pulse, reset while busy.
	$(HW) python3 tb/gru_block/run_protocol.py
	@echo "verify-step4: PASS"

# ---- Step 5: verification and evaluation (needs make setup-pdk for the synthesis library) ----
verify-step5:
	$(TIMEIT) results/step5/runtime.json verify-step5 -- $(MAKE) --no-print-directory _verify-step5

_verify-step5:
	@# The regression passes on every array (block 0, every committed vector file).
	$(HW) python3 tb/gru_block/run_regression.py
	$(PY) eval/cycles.py
	$(HW) python3 eval/synth.py
	@# Cycle counts and synthesized areas reproduce exactly (same tool versions: the wmcgra-hw image).
	git diff --exit-code -- results/step5/regression.json results/step5/cycles.csv results/step5/synth.json
	$(PY) eval/plots.py
	@echo "verify-step5: PASS"

# ---- Step 6: write-up and one-command reproduction ----
# docs/slides.html and docs/WRITEUP_CONCISE.md match the committed results, every result number in
# docs/WRITEUP.md cites a results/ file, and make reproduce-fast passes in a
# fresh clone of this commit (scripts/verify_fresh_clone.sh; uses this checkout's setup artifacts).
verify-step6:
	$(TIMEIT) results/step6/runtime.json verify-step6 -- $(MAKE) --no-print-directory _verify-step6

_verify-step6:
	@# The slides and the concise write-up match the committed results. This runs before the fresh
	@# clone, which rewrites results/step6/reproduce_fast.* (quoted by both) with this run's record.
	$(MAKE) --no-print-directory summaries-check
	@# The fresh clone: it writes results/step6/reproduce_fast.md, which the write-up cites.
	scripts/verify_fresh_clone.sh
	$(PY) scripts/check_writeup.py
	@echo "verify-step6: PASS"

# ---- Step 7: theoretical exploration, dyn/dynhid0 on the same arrays (needs make setup-cgrame) ----
# The layer in front of the GRU mapped on main's three arrays as built, each mapping simulated on its
# generated RTL against the native C (no golden model, no RTL run of the step: docs/WRITEUP.md, Step 7).
verify-step7:
	$(TIMEIT) results/step7/runtime.json verify-step7 -- $(MAKE) --no-print-directory _verify-step7

_verify-step7:
	$(PY) explore/dynhid0/kernels/gen_mac.py --check
	@# Every committed mapped row maps again, at its II, and its RTL test gives the committed result.
	$(HW) python3 explore/dynhid0/explore.py --check
	@# The composed block step is what those mappings and main's Step 5 results give.
	$(PY) explore/dynhid0/compose.py --check
	@echo "verify-step7: PASS"

# ---- Team summaries, generated from results/ (every number is read from its results/ file) ----
slides:            # docs/slides.html (team deck) and docs/checkin_slides.html (10-minute check-in)
	$(PY) scripts/make_slides.py
	$(PY) scripts/make_checkin_slides.py
writeup-concise:   # docs/WRITEUP_CONCISE.md: each step and its results, briefly
	$(PY) scripts/make_writeup_concise.py
summaries-check:   # the decks and the concise write-up are what the committed results produce
	$(PY) scripts/make_slides.py --check
	$(PY) scripts/make_checkin_slides.py --check
	$(PY) scripts/make_writeup_concise.py --check

# Setup check, then verify-step0 ... verify-step5 and verify-step7 (committed inputs; no training, no network).
reproduce-fast:
	scripts/reproduce.sh --fast

# Retrain and regenerate everything, then reproduce-fast (hours; asks first).
reproduce-full:
	scripts/reproduce.sh --full
