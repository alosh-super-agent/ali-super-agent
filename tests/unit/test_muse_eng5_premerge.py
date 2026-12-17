"""Pre-merge suite contracts without executing a live workflow."""

import importlib.util
from pathlib import Path
import subprocess

import pytest


def gate():
    path = Path(__file__).resolve().parents[2] / "scripts" / "muse_pre_merge.py"
    spec = importlib.util.spec_from_file_location("muse_pre_merge", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_all_required_stages_run_and_failure_blocks():
    seen = []

    def run(name):
        seen.append(name)
        return {"arabic-acceptance": 1, "security": 2}.get(name, 0)

    checks = gate().evaluate(run)
    assert seen == ["unit", "arabic-acceptance", "security", "secret-scan"]
    assert checks == {"unit": "pass", "arabic-acceptance": "fail", "security": "error", "secret-scan": "pass"}


def test_missing_dependency_is_a_gate_error_not_a_pass():
    def run(_name):
        raise FileNotFoundError("fixture executable missing")

    assert set(gate().evaluate(run).values()) == {"error"}


def test_stage_env_does_not_inherit_model_or_credential_values(tmp_path):
    env = gate().fixture_env(tmp_path, tmp_path, {"PATH": "/usr/bin", "A30_EVAL_MODEL_KEY": "fixture", "HTTP_PROXY": "fixture"})
    assert env["HOME"] == str(tmp_path)
    assert env["APP_ENV"] == "development"
    assert "A30_EVAL_MODEL_KEY" not in env and "HTTP_PROXY" not in env


def test_dirty_checkout_is_not_reported_against_a_clean_commit(tmp_path):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    tracked = tmp_path / "fixture.txt"
    tracked.write_text("initial\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "fixture.txt"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/nonexistent", "commit", "-qm", "initial"], check=True)
    gate().resolve_inputs(tmp_path, "HEAD")
    tracked.write_text("modified\n", encoding="utf-8")
    with pytest.raises(ValueError, match="clean checkout"):
        gate().resolve_inputs(tmp_path, "HEAD")
