"""Check durable restart semantics without a real provider or account."""

import sqlite3
import subprocess
import sys

from worker.muse_task_proof import ReceiptJournal, TaskProof


CHILD = '''
import os, sys
from worker.muse_task_proof import ReceiptJournal, TaskProof
state, receipts, mode = sys.argv[1:]
tasks, journal = TaskProof(state), ReceiptJournal(receipts)
if mode == "before-receipt":
    journal.record = lambda *args: os._exit(72)
if mode == "after-receipt":
    tasks._finish = lambda *args: os._exit(73)
print(tasks.resume("task-fixture", journal))
'''


def setup(tmp_path):
    state, receipts = tmp_path / "state.db", tmp_path / "receipts.db"
    tasks, journal = TaskProof(state), ReceiptJournal(receipts)
    tasks.create("task-fixture", "origin-fixture", "tag-blue")
    return tasks, journal, state, receipts


def worker(state, receipts, mode="normal"):
    return subprocess.run(
        [sys.executable, "-B", "-c", CHILD, str(state), str(receipts), mode],
        capture_output=True, text=True, check=False, timeout=10,
    )


def normal(state, receipts):
    run = worker(state, receipts)
    assert run.returncode == 0, run.stderr
    return run.stdout.strip()


def test_wait_resume_and_replay_in_distinct_worker_processes(tmp_path):
    tasks, journal, state, receipts = setup(tmp_path)
    assert normal(state, receipts) == "awaiting_approval"
    assert normal(state, receipts) == "awaiting_approval"
    assert journal.count() == 0
    assert tasks.result_for("task-fixture", "origin-fixture") is None
    review = tasks.review("task-fixture")
    assert tasks.approve(review)
    assert not tasks.approve(review)
    assert normal(state, receipts) == "completed"
    assert normal(state, receipts) == "completed"
    assert journal.count() == 1
    assert tasks.result_for("task-fixture", "origin-fixture") == "tag-blue"
    assert tasks.result_for("task-fixture", "different-origin") is None


def test_changed_input_and_cancelled_request_cannot_use_old_decision(tmp_path):
    tasks, journal, state, receipts = setup(tmp_path)
    old = tasks.review("task-fixture")
    assert tasks.approve(old)
    assert tasks.edit("task-fixture", "tag-green")
    assert not tasks.approve(old)
    assert normal(state, receipts) == "awaiting_approval"
    assert tasks.approve(tasks.review("task-fixture"))
    assert tasks.cancel("task-fixture")
    assert normal(state, receipts) == "cancelled"
    assert journal.count() == 0


def test_restarts_reconcile_an_independent_receipt_without_repeating(tmp_path):
    tasks, journal, state, receipts = setup(tmp_path)
    assert tasks.approve(tasks.review("task-fixture"))
    assert worker(state, receipts, "after-receipt").returncode == 73
    assert journal.count() == 1
    assert tasks.result_for("task-fixture", "origin-fixture") is None
    assert normal(state, receipts) == "completed"
    assert normal(state, receipts) == "completed"
    assert journal.count() == 1
    assert tasks.result_for("task-fixture", "origin-fixture") == "tag-blue"


def test_restart_keeps_unknown_if_receipt_is_missing_and_does_not_retry(tmp_path):
    tasks, journal, state, receipts = setup(tmp_path)
    assert tasks.approve(tasks.review("task-fixture"))
    assert worker(state, receipts, "before-receipt").returncode == 72
    assert normal(state, receipts) == "unknown_outcome"
    assert normal(state, receipts) == "unknown_outcome"
    with sqlite3.connect(state) as db:
        assert db.execute("SELECT state FROM tasks").fetchone() == ("unknown_outcome",)
    assert journal.count() == 0
    assert tasks.result_for("task-fixture", "origin-fixture") is None
