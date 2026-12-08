"""Regression tests for the CI test-runner guard (scripts/ci_pytest_guard.sh) and the workflow that uses it.

Defect corrected: the workflow used `pytest -rs 2>&1 | tee pytest.log` under GitHub's default `bash -e` (no pipefail), so a
failing pytest exited 0. These tests run the real guard script against *fake* pytest commands (SYNTHETIC stand-ins that only
print and exit) to prove failures and skips now fail the step. They do not execute GitHub Actions itself.
"""

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "ci_pytest_guard.sh"
WORKFLOW = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash not available")


def _fake(tmp_path, body, name="fake_pytest.sh"):
    p = tmp_path / name
    p.write_text("#!/usr/bin/env bash\n" + body + "\n")
    p.chmod(0o755)
    return p


def _run_guard(tmp_path, body, extra_env=None):
    fake = _fake(tmp_path, body)
    env = {"PATH": "/usr/bin:/bin", "PYTEST_CMD": str(fake), "PYTEST_LOG": str(tmp_path / "log.txt")}
    env.update(extra_env or {})
    # Mirror GitHub's default step shell (`bash -e {0}`), which runs `bash scripts/ci_pytest_guard.sh` as the step command.
    return subprocess.run(["bash", "-e", "-c", f"bash {GUARD}"], capture_output=True, text=True, env=env, cwd=tmp_path)


def test_guard_also_works_when_errexit_is_inherited(tmp_path):
    fake = _fake(tmp_path, "echo 'boom'; exit 1")
    env = {"PATH": "/usr/bin:/bin", "PYTEST_CMD": str(fake), "PYTEST_LOG": str(tmp_path / "log.txt")}
    r = subprocess.run(["bash", "-e", str(GUARD)], capture_output=True, text=True, env=env, cwd=tmp_path)
    assert r.returncode == 1 and "boom" in r.stdout


def test_old_pattern_swallowed_failures(tmp_path):
    """Documents the original defect: a failing command piped to tee exits 0 without pipefail, 1 with it."""
    fake = _fake(tmp_path, "echo '1 failed'; exit 1")
    plain = subprocess.run(["bash", "-e", "-c", f"{fake} 2>&1 | tee {tmp_path}/o.log"], capture_output=True, cwd=tmp_path)
    piped = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", f"{fake} 2>&1 | tee {tmp_path}/o.log"], capture_output=True, cwd=tmp_path)
    assert plain.returncode == 0  # the bug
    assert piped.returncode == 1  # what pipefail fixes


def test_guard_fails_when_tests_fail(tmp_path):
    r = _run_guard(tmp_path, "echo '2 failed, 10 passed'; exit 1")
    assert r.returncode == 1 and "2 failed" in r.stdout and "pytest exited with status 1" in r.stdout


def test_guard_propagates_other_exit_codes(tmp_path):
    assert _run_guard(tmp_path, "echo 'no tests ran'; exit 5").returncode == 5


def test_guard_fails_when_a_test_is_skipped(tmp_path):
    r = _run_guard(tmp_path, "echo 'SKIPPED [1] tests/x.py:1: could not import streamlit'; echo '10 passed, 1 skipped'; exit 0")
    assert r.returncode == 1 and "skipped" in r.stdout


def test_guard_passes_when_everything_passes_and_nothing_is_skipped(tmp_path):
    r = _run_guard(tmp_path, "echo '12 passed'; exit 0")
    assert r.returncode == 0 and "no skipped tests" in r.stdout


def test_guard_shows_full_output_even_on_failure(tmp_path):
    r = _run_guard(tmp_path, "echo 'line-a'; echo 'line-b'; exit 3")
    assert "line-a" in r.stdout and "line-b" in r.stdout


# ------------------------------------------------------------------ the workflow itself (text checks; not an Actions run)
def test_workflow_uses_guard_and_no_unsafe_pipe_to_tee():
    assert "scripts/ci_pytest_guard.sh" in WORKFLOW
    assert not re.search(r"pytest[^\n]*\|\s*tee", WORKFLOW)
    step = WORKFLOW.split("Full test suite", 1)[1].split("\n  audit:", 1)[0]
    assert "shell: bash" in step


def test_workflow_preserves_python_matrix_and_required_steps():
    assert 'python-version: ["3.10", "3.11", "3.12", "3.13"]' in WORKFLOW
    for needle in ("ruff check .", "mypy", "--verify-only", "tests/test_certification.py", "python main.py", "docker build"):
        assert needle in WORKFLOW, needle
    cert = WORKFLOW.split("Certification contract", 1)[1].split("- name:", 1)[0]
    assert "set -euo pipefail" in cert


def test_guard_script_enables_pipefail_and_is_executable():
    text = GUARD.read_text(encoding="utf-8")
    assert "set -uo pipefail" in text and "set +e" in text and "|" not in text.split("$PYTEST_CMD -rs", 1)[1].splitlines()[0]
    assert GUARD.stat().st_mode & 0o111


# ================================================================== Phase 6.1: colour-independent skip detection
# Defect: with FORCE_COLOR=1 pytest prints "ESC[33mSKIPPED ESC[0m ..."; `grep "^SKIPPED"` missed it and the guard passed.
# The fakes below are SYNTHETIC stand-ins that print and exit. `STUBBORN_*` fakes always print ANSI colour (they ignore
# --color=no, like a wrapper that re-enables colour), which exercises the ANSI-stripping defence on its own.
ESC = "\\033"  # as written inside printf in the fake scripts

STUBBORN_SKIP = (
    f"printf '{ESC}[33mSKIPPED{ESC}[0m [1] tests/x.py:1: could not import streamlit\\n'; "
    f"printf '{ESC}[32m10 passed{ESC}[0m, {ESC}[33m1 skipped{ESC}[0m in 0.1s\\n'; exit 0"
)
STUBBORN_MULTI_SKIP = (
    f"printf '{ESC}[33mSKIPPED{ESC}[0m [1] tests/a.py:1: no plotly\\n'; "
    f"printf '{ESC}[33mSKIPPED{ESC}[0m [2] tests/b.py:2: no streamlit\\n'; "
    f"printf '{ESC}[32m{ESC}[1m229 passed{ESC}[0m, {ESC}[33m3 skipped{ESC}[0m in 5s\\n'; exit 0"
)
STUBBORN_CLEAN = f"printf '{ESC}[32m{ESC}[32m{ESC}[1m232 passed{ESC}[0m{ESC}[32m in 15.8s{ESC}[0m\\n'; exit 0"
STUBBORN_FAIL = f"printf '{ESC}[31m2 failed{ESC}[0m, 10 passed\\n'; exit 1"

# Mimics real pytest colour logic: colour only when a force variable is set and --color=no was NOT passed.
ENV_AWARE = r"""
colour=0
for a in "$@"; do [ "$a" = "--color=no" ] && no=1; done
if [ -z "${no:-}" ] && { [ -n "${FORCE_COLOR:-}" ] || [ "${PY_COLORS:-}" = "1" ] || [[ "${PYTEST_ADDOPTS:-}" == *"--color=yes"* ]]; }; then colour=1; fi
if [ "$colour" = 1 ]; then
  printf '\033[33mSKIPPED\033[0m [1] tests/x.py:1: reason\n\033[33m1 skipped\033[0m in 0.1s\n'
else
  printf 'SKIPPED [1] tests/x.py:1: reason\n1 skipped in 0.1s\n'
fi
exit 0
"""
FORCE_VARIABLES = [
    {"FORCE_COLOR": "1"},
    {"FORCE_COLOR": "true"},
    {"CLICOLOR_FORCE": "1"},
    {"PY_COLORS": "1"},
    {"PYTEST_ADDOPTS": "--color=yes"},
    {"FORCE_COLOR": "1", "CLICOLOR_FORCE": "1", "PY_COLORS": "1", "PYTEST_ADDOPTS": "--color=yes"},
]


def test_scenario1_plain_skip_summary_only_is_detected(tmp_path):
    """Only the 'N skipped' summary (no SKIPPED detail line) must also fail."""
    r = _run_guard(tmp_path, "echo '9 passed, 1 skipped in 1s'; exit 0")
    assert r.returncode == 1 and "skips are not allowed" in r.stdout


def test_scenario2_ansi_coloured_skip_is_detected(tmp_path):
    r = _run_guard(tmp_path, STUBBORN_SKIP)
    assert r.returncode == 1 and "skips are not allowed" in r.stdout


def test_scenario2b_colour_codes_split_the_count_from_the_word(tmp_path):
    r = _run_guard(tmp_path, f"printf '{ESC}[33m1{ESC}[0m skipped\\n'; exit 0")
    assert r.returncode == 1


def test_scenario3_multiple_skips_plain_and_coloured(tmp_path):
    assert _run_guard(tmp_path, STUBBORN_MULTI_SKIP).returncode == 1
    plain = "echo 'SKIPPED [1] a'; echo 'SKIPPED [2] b'; echo '3 passed, 2 skipped'; exit 0"
    assert _run_guard(tmp_path, plain).returncode == 1


def test_scenario4_clean_run_passes_with_and_without_colour(tmp_path):
    assert _run_guard(tmp_path, "echo '232 passed in 15s'; exit 0").returncode == 0
    r = _run_guard(tmp_path, STUBBORN_CLEAN)  # coloured clean output must not be a false positive
    assert r.returncode == 0 and "no skipped tests" in r.stdout


def test_scenario5_failure_is_reported_with_and_without_colour(tmp_path):
    r = _run_guard(tmp_path, STUBBORN_FAIL)
    assert r.returncode == 1 and "pytest exited with status 1" in r.stdout


def test_scenario6_crash_exit_codes_and_signals_propagate(tmp_path):
    assert _run_guard(tmp_path, f"printf '{ESC}[31mINTERNALERROR{ESC}[0m\\n'; exit 3").returncode == 3
    r = _run_guard(tmp_path, "echo 'segfault soon'; kill -SEGV $$")
    assert r.returncode == 139 and "segfault soon" in r.stdout


@pytest.mark.parametrize("force_env", FORCE_VARIABLES, ids=lambda e: "+".join(sorted(e)))
def test_scenario7_forced_colour_environment_cannot_hide_skips(tmp_path, force_env):
    """Env-aware fake: colour only if a force variable is set and --color=no is absent. Either defence alone suffices."""
    r = _run_guard(tmp_path, ENV_AWARE, extra_env=force_env)
    assert r.returncode == 1, r.stdout
    assert "skips are not allowed" in r.stdout


@pytest.mark.parametrize("force_env", FORCE_VARIABLES, ids=lambda e: "+".join(sorted(e)))
def test_scenario7b_stripping_alone_still_catches_forced_colour(tmp_path, force_env):
    """A stubborn fake ignores --color=no entirely, so only the ANSI-stripping defence can catch the skip."""
    r = _run_guard(tmp_path, STUBBORN_SKIP, extra_env=force_env)
    assert r.returncode == 1


def test_guard_passes_color_no_to_pytest(tmp_path):
    marker = tmp_path / "args.txt"
    _run_guard(tmp_path, f'echo "$@" > {marker}; echo "3 passed"; exit 0')
    assert "--color=no" in marker.read_text() and "-rs" in marker.read_text()


def test_guard_keeps_full_raw_output_in_log_and_console(tmp_path):
    r = _run_guard(tmp_path, STUBBORN_SKIP)
    log = (tmp_path / "log.txt").read_text()
    assert "\x1b[33mSKIPPED" in log  # raw log is not altered
    assert "could not import streamlit" in r.stdout


@pytest.mark.parametrize("force_env", [{"FORCE_COLOR": "1"}, {"CLICOLOR_FORCE": "1"}, {}], ids=["FORCE_COLOR", "CLICOLOR_FORCE", "plain"])
def test_real_pytest_with_a_skip_fails_the_guard(tmp_path, force_env):
    """Uses the REAL pytest (not a fake) on a tiny throw-away test file that skips one test."""
    (tmp_path / "test_tmp_skip.py").write_text("import pytest\n\ndef test_ok():\n    pass\n\n@pytest.mark.skip(reason='r')\ndef test_s():\n    pass\n")
    r = _run_real(tmp_path, force_env)
    assert r.returncode == 1 and "skips are not allowed" in r.stdout


def test_real_pytest_clean_run_passes_the_guard_even_with_forced_colour(tmp_path):
    (tmp_path / "test_tmp_ok.py").write_text("def test_ok():\n    assert True\n")
    r = _run_real(tmp_path, {"FORCE_COLOR": "1"})
    assert r.returncode == 0 and "no skipped tests" in r.stdout


def test_real_pytest_failure_fails_the_guard_under_forced_colour(tmp_path):
    (tmp_path / "test_tmp_fail.py").write_text("def test_bad():\n    assert False\n")
    r = _run_real(tmp_path, {"FORCE_COLOR": "1"})
    assert r.returncode == 1 and "pytest exited with status 1" in r.stdout


def _run_real(tmp_path, force_env):
    py = sys.executable
    env = {"PATH": f"{Path(py).parent}:/usr/bin:/bin", "PYTEST_CMD": f"{py} -m pytest -p no:cacheprovider --rootdir={tmp_path}",
           "PYTEST_LOG": str(tmp_path / "log.txt"), "HOME": os.environ.get("HOME", "/tmp")}
    env.update(force_env)
    return subprocess.run(["bash", "-e", "-c", f"bash {GUARD}"], capture_output=True, text=True, env=env, cwd=tmp_path)


def test_workflow_step_still_uses_guard_after_phase_6_1():
    assert "bash scripts/ci_pytest_guard.sh" in WORKFLOW
    assert "--color=no" in GUARD.read_text(encoding="utf-8") and "sed -E" in GUARD.read_text(encoding="utf-8")
