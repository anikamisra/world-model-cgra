#!/usr/bin/env bash
# `make reproduce-fast` in a fresh clone of this commit (make verify-step6, spec §6 Step 6).
# The clone shares this checkout's setup: the venv, $WMCGRA_ARTIFACTS (image, CGRA-ME build, liberty)
# and CGRA-ME's source ($CGRA_ME_ROOT). Its DreamerV3 submodule is cloned from this checkout's, so no
# network is needed. Only committed files are used: uncommitted changes are not in the clone.
# The clone's reproduction record (results/step6/reproduce_fast.{json,md}) is copied back here;
# the clone is removed when everything passes and kept for inspection otherwise.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/env.sh
repo="$(pwd)"
[ -z "$(git status --porcelain --untracked-files=no)" ] || echo "verify_fresh_clone: note: uncommitted changes are not tested" >&2
work="$(mktemp -d "${TMPDIR:-/tmp}/wmcgra-fresh-XXXXXX")"
git clone -q --no-local "$repo" "$work/repo"
git -C "$work/repo" checkout -q "$(git rev-parse HEAD)"
git -C "$work/repo" submodule init -q
git -C "$work/repo" config submodule.third_party/dreamerv3.url "$repo/third_party/dreamerv3"
git -C "$work/repo" -c protocol.file.allow=always submodule update -q
echo "verify_fresh_clone: $(git -C "$work/repo" log --oneline -1) in $work/repo"
export CGRA_ME_ROOT WMCGRA_VENV WMCGRA_ARTIFACTS
rc=0
make -C "$work/repo" --no-print-directory reproduce-fast || rc=$?
cp "$work/repo"/results/step6/reproduce_fast.{json,md} results/step6/ 2>/dev/null || true
if [ "$rc" = 0 ]; then rm -rf "$work"; echo "verify_fresh_clone: PASS"; else echo "verify_fresh_clone: FAIL (clone kept: $work)" >&2; fi
exit "$rc"
