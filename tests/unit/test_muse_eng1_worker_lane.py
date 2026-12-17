"""Real poll-entry integration using only explicitly provisioned fixture stores."""

from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from worker import main as worker
from worker.muse_task_proof import ReceiptJournal, TaskProof


FLAG = "MUSE_SYNTHETIC_WORKER_LANE"


def provision(path: Path):
    tasks = TaskProof(path / "muse-fixture-tasks.db")
    journal = ReceiptJournal(path / "muse-fixture-receipts.db")
    tasks.create("task-a", "origin-a", "fixture-mark")
    return tasks, journal


def poll(path: Path):
    code = '''from pathlib import Path
import sys
from worker.main import process_pending_tasks
print(process_pending_tasks(fixture_lane=(Path(sys.argv[1]), 'task-a')))
'''
    call = subprocess.run([sys.executable, "-B", "-c", code, str(path)], capture_output=True, text=True, timeout=10)
    assert call.returncode == 0, call.stderr
    return int(call.stdout.strip())


def test_flagged_worker_poll_counts_only_one_new_completion_across_restarts(tmp_path, monkeypatch):
    tasks, journal = provision(tmp_path)
    monkeypatch.setenv(FLAG, "1")
    monkeypatch.setenv("APP_ENV", "development")
    assert poll(tmp_path) == 0
    assert journal.count() == 0
    assert tasks.approve(tasks.review("task-a"))
    assert poll(tmp_path) == 1
    assert poll(tmp_path) == 0
    assert journal.count() == 1
    assert tasks.result_for("task-a", "origin-a") == "fixture-mark"


@pytest.mark.parametrize("flag,environment", [(None, "development"), ("1", "production"), ("1", "staging")])
def test_flag_is_opt_in_and_development_only(tmp_path, monkeypatch, flag, environment):
    tasks, journal = provision(tmp_path)
    assert tasks.approve(tasks.review("task-a"))
    if flag is None:
        monkeypatch.delenv(FLAG, raising=False)
    else:
        monkeypatch.setenv(FLAG, flag)
    monkeypatch.setenv("APP_ENV", environment)
    with pytest.raises(ValueError, match="fixture lane is disabled"):
        worker.process_pending_tasks(fixture_lane=(tmp_path, "task-a"))
    assert journal.count() == 0


def test_unmarked_database_is_never_treated_as_a_fixture(tmp_path, monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    monkeypatch.setenv("APP_ENV", "development")
    ReceiptJournal(tmp_path / "muse-fixture-receipts.db")
    with sqlite3.connect(tmp_path / "muse-fixture-tasks.db") as db:
        db.execute("CREATE TABLE other_local_demo (id TEXT)")
    with pytest.raises(ValueError, match="fixture stores"):
        worker.process_pending_tasks(fixture_lane=(tmp_path, "task-a"))
    with sqlite3.connect(tmp_path / "muse-fixture-tasks.db") as db:
        assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [("other_local_demo",)]
