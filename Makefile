# world-model-cgra: DreamerV3 RSSM GRU step on a CGRA.
# Run from the repo root. See docs/WRITEUP.md for what each step does.
#   make setup          host venv + hardware container + CGRA-ME build (needs network once)
#   make verify-stepN   checks for step N (no network, no training)
SHELL := bash
.SHELLFLAGS := -eu -o pipefail -c
PY := .venv/bin/python
HW := scripts/hw.sh

.PHONY: setup _setup _verify-step0 submodules setup-python setup-docker setup-cgrame check-env test \
        verify-step0 verify-step1 verify-step2 verify-step3 verify-step4 verify-step5 verify-step6 \
        reproduce-fast reproduce-full

# Wall times of setup and verify targets are recorded in results/stepN/runtime.json.
TIMEIT = python3 scripts/timeit.py

setup:
	$(TIMEIT) results/step0/runtime.json setup -- $(MAKE) --no-print-directory _setup

_setup: submodules setup-python setup-docker setup-cgrame

submodules:
	git submodule update --init --recursive

setup-python:
	scripts/setup_python.sh

setup-docker:
	scripts/setup_docker.sh

setup-cgrame: setup-docker
	$(HW) scripts/setup_cgrame.sh

# Tool inventory (host and container). Home directory is abbreviated to ~ in the saved copy.
check-env:
	@mkdir -p results/step0
	scripts/check_env.sh | sed "s#$$HOME#~#g" | tee results/step0/env.txt

test:
	@echo "no unit tests yet (Step 1 adds golden/tests)"

# ---- Step 0: environment, scaffolding, toolchain proof ----
verify-step0:
	$(TIMEIT) results/step0/runtime.json verify-step0 -- $(MAKE) --no-print-directory _verify-step0

_verify-step0: check-env
	$(PY) -c "import jax; d = jax.devices('cpu'); print('JAX CPU devices:', d); assert d"
	$(PY) scripts/dreamer_smoke.py
	$(HW) python3 tb/cgrame_smoke/probes.py
	$(HW) python3 tb/cgrame_smoke/run_smoke.py
	@echo "verify-step0: PASS"

# ---- later steps: implemented by their own PRs ----
verify-step1 verify-step2 verify-step3 verify-step4 verify-step5 verify-step6:
	@echo "$@: not implemented yet"; exit 1

reproduce-fast:
	@echo "reproduce-fast: added in Step 6 (scripts/reproduce.sh --fast)"; exit 1

reproduce-full:
	@echo "reproduce-full: added in Step 6 (scripts/reproduce.sh --full)"; exit 1
