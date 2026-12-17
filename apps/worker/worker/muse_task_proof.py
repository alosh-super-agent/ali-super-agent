"""Synthetic SQLite restart proof for ENG-1, not a worker runtime integration.

Neither store is an auth service. The receipt journal is an inert stand-in
with a deterministic, exact witness, not a claim about a real provider.
"""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import sqlite3


_TASKS_DB = 0x4D555331
_RECEIPTS_DB = 0x4D555332


@contextmanager
def _db(path, *, write=False):
    with closing(sqlite3.connect(path, timeout=5)) as db, db:
        db.row_factory = sqlite3.Row
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db


def _seal(db, expected):
    current = db.execute("PRAGMA application_id").fetchone()[0]
    if current == expected:
        return
    if current != 0 or db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
        raise ValueError("Existing database is not a Muse fixture store")
    db.execute(f"PRAGMA application_id={expected}")


def _marked_file(path: Path, expected: int) -> bool:
    if path.is_symlink() or not path.is_file():
        return False
    try:
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute("PRAGMA application_id").fetchone()[0] == expected
    except sqlite3.Error:
        return False


def poll_fixture_lane(directory: Path, task_id: str) -> int:
    task_path = directory / "muse-fixture-tasks.db"
    receipt_path = directory / "muse-fixture-receipts.db"
    if not _marked_file(task_path, _TASKS_DB) or not _marked_file(receipt_path, _RECEIPTS_DB):
        raise ValueError("The fixture lane requires two explicitly provisioned fixture stores")
    _, did_complete = TaskProof(task_path).resume_transition(task_id, ReceiptJournal(receipt_path))
    return int(did_complete)


@dataclass(frozen=True)
class Review:
    task_id: str
    origin: str
    revision: int
    tag: str

    def key(self):
        return (self.task_id, self.origin, self.revision, self.tag)


class ReceiptJournal:
    """Effect and receipt are the same inert, independently persisted record."""

    def __init__(self, path):
        self.path = path
        with _db(path, write=True) as db:
            _seal(db, _RECEIPTS_DB)
            db.execute("""CREATE TABLE IF NOT EXISTS receipts (
                task TEXT NOT NULL, origin TEXT NOT NULL, revision INTEGER NOT NULL,
                tag TEXT NOT NULL, PRIMARY KEY (task, origin, revision)
            )""")

    def record(self, review):
        with _db(self.path, write=True) as db:
            # A duplicate dispatch raises, rather than hiding it in a count.
            db.execute("INSERT INTO receipts VALUES (?, ?, ?, ?)", review.key())

    def has_exact_receipt(self, review):
        with _db(self.path) as db:
            return db.execute(
                "SELECT 1 FROM receipts WHERE task=? AND origin=? AND revision=? AND tag=?",
                review.key(),
            ).fetchone() is not None

    def count(self):
        with _db(self.path) as db:
            return db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]


class TaskProof:
    def __init__(self, path):
        self.path = path
        with _db(path, write=True) as db:
            _seal(db, _TASKS_DB)
            db.execute("""CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY, origin TEXT NOT NULL, revision INTEGER NOT NULL,
                tag TEXT NOT NULL, state TEXT NOT NULL, result TEXT
            )""")

    def create(self, task_id, origin, tag):
        with _db(self.path, write=True) as db:
            db.execute("INSERT INTO tasks VALUES (?, ?, 1, ?, 'awaiting_approval', NULL)",
                       (task_id, origin, tag))

    @staticmethod
    def _get(db, task_id):
        row = db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(task_id)
        return row

    @staticmethod
    def _review(row):
        return Review(row["id"], row["origin"], row["revision"], row["tag"])

    def review(self, task_id):
        with _db(self.path) as db:
            return self._review(self._get(db, task_id))

    def approve(self, review):
        with _db(self.path, write=True) as db:
            return db.execute("""UPDATE tasks SET state='approved'
                WHERE id=? AND origin=? AND revision=? AND tag=? AND state='awaiting_approval'""",
                              review.key()).rowcount == 1

    def edit(self, task_id, tag):
        with _db(self.path, write=True) as db:
            return db.execute("""UPDATE tasks SET tag=?, revision=revision+1, state='awaiting_approval'
                WHERE id=? AND state IN ('awaiting_approval', 'approved')""", (tag, task_id)).rowcount == 1

    def cancel(self, task_id):
        with _db(self.path, write=True) as db:
            return db.execute("""UPDATE tasks SET state='cancelled'
                WHERE id=? AND state IN ('awaiting_approval', 'approved')""", (task_id,)).rowcount == 1

    def _finish(self, review):
        with _db(self.path, write=True) as db:
            update = db.execute("""UPDATE tasks SET state='completed', result=tag
                WHERE id=? AND origin=? AND revision=? AND tag=? AND state IN ('attempted', 'unknown_outcome')""", review.key())
            return self._get(db, review.task_id)["state"], update.rowcount == 1

    def resume(self, task_id, journal):
        state, _ = self.resume_transition(task_id, journal)
        return state

    def resume_transition(self, task_id, journal):
        with _db(self.path, write=True) as db:
            row = self._get(db, task_id)
            review, state = self._review(row), row["state"]
            if state == "approved":
                db.execute("UPDATE tasks SET state='attempted' WHERE id=?", (task_id,))
        # The committed attempt precedes the effect. Restart never claims it again.
        if state == "approved":
            journal.record(review)
        elif state not in ("attempted", "unknown_outcome"):
            return state, False
        if not journal.has_exact_receipt(review):
            with _db(self.path, write=True) as db:
                db.execute("""UPDATE tasks SET state='unknown_outcome'
                    WHERE id=? AND origin=? AND revision=? AND tag=? AND state='attempted'""",
                           review.key())
                return self._get(db, task_id)["state"], False
        return self._finish(review)

    def result_for(self, task_id, origin):
        with _db(self.path) as db:
            row = db.execute("SELECT result FROM tasks WHERE id=? AND origin=? AND state='completed'",
                             (task_id, origin)).fetchone()
            return row["result"] if row is not None else None
