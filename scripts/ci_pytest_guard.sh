#!/usr/bin/env bash
# Run the full test suite for CI and fail on ANY failure or ANY skipped test.
#
# Why a script: the original workflow step was `pytest -rs 2>&1 | tee pytest.log`. GitHub's default shell is
# `bash -e {0}` WITHOUT pipefail, so a failing pytest was masked by tee's exit status 0. Here pytest's output goes to a file
# (no pipe), its exit status is captured explicitly, and `pipefail` is enabled as defence in depth.
#
# Colour robustness (Phase 6.1): with FORCE_COLOR=1 pytest prefixes the skip summary with ANSI escape codes
# ("ESC[33mSKIPPED ESC[0m ..."), so a plain `grep "^SKIPPED"` missed real skips and the guard passed. Two independent defences:
#   1. pytest is run with --color=no (an explicit command-line choice overrides FORCE_COLOR / PY_COLORS / PYTEST_ADDOPTS);
#   2. ANSI escape sequences are stripped from a copy of the log before it is inspected, so detection does not depend on
#      colour settings even if a wrapper or plugin re-enables colour.
# Skips are detected from both the "SKIPPED [n] ..." detail lines (-rs) and the "N skipped" summary count.
# The full, unmodified output is still printed.
#
# Environment (for testing the guard itself): PYTEST_CMD (default "python -m pytest"), PYTEST_LOG (default pytest.log).
set -uo pipefail
set +e  # we capture pytest's status ourselves; works even if the caller exported errexit

PYTEST_CMD="${PYTEST_CMD:-python -m pytest}"
LOG="${PYTEST_LOG:-pytest.log}"
CLEAN="${LOG}.plain"

# shellcheck disable=SC2086  # PYTEST_CMD is intentionally word-split
$PYTEST_CMD -rs --color=no > "$LOG" 2>&1
status=$?
cat "$LOG"

if [ "$status" -ne 0 ]; then
  echo "::error::pytest exited with status $status"
  exit "$status"
fi

# Strip ANSI CSI sequences (ESC [ ... final-byte) and carriage returns, then inspect the plain text.
ESC="$(printf '\033')"
sed -E "s/${ESC}\\[[0-9;?]*[ -/]*[@-~]//g; s/\\r//g" "$LOG" > "$CLEAN"
sed_status=$?
if [ "$sed_status" -ne 0 ]; then
  echo "::error::could not normalise the pytest log; refusing to report success"
  exit 1
fi

if grep -Eq '^[[:space:]]*SKIPPED|(^|[^0-9])[0-9]+ skipped([^A-Za-z]|$)' "$CLEAN"; then
  echo "::error::tests were skipped (missing optional dependency?); skips are not allowed in CI"
  rm -f "$CLEAN"
  exit 1
fi
rm -f "$CLEAN"
echo "pytest passed with no skipped tests"
