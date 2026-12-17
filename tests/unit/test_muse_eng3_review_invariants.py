"""Sanitized local tests for benign provenance and read-only retention."""

from contextlib import closing
from datetime import datetime, timezone
import sqlite3

from app.services.memory_retention import run_retention
from app.untrusted import wrap_untrusted


def test_read_only_context_retains_text_and_source_as_separate_parts():
    note = "ملاحظة تجريبية: عنوان اجتماع QA-12."
    envelope = wrap_untrusted(note, source="fixture-document")
    head, data, tail = envelope.splitlines()
    assert 'source="fixture-document"' in head
    assert data == note
    assert "UNTRUSTED_EXTERNAL_DATA" in tail


def test_retention_preview_is_tenant_scoped_and_leaves_both_rows_unchanged():
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE memory_items (
            id TEXT, tenant_id TEXT, status TEXT, expires_at TEXT, created_at TEXT, content TEXT
        )""")
        for key, tenant in (("a", "fixture-a"), ("b", "fixture-b")):
            db.execute("INSERT INTO memory_items VALUES (?, ?, 'active', ?, ?, ?)",
                       (key, tenant, "2020-01-02T00:00:00Z", "2020-01-01T00:00:00Z", "synthetic note"))
        before = db.total_changes
        out = run_retention(db, tenant_id="fixture-a", now=datetime(2026, 12, 18, tzinfo=timezone.utc))
        assert out == {"dry_run": True, "expired": ["a"], "stale_candidates": []}
        assert db.total_changes == before
        assert [r[0] for r in db.execute("SELECT status FROM memory_items ORDER BY id")] == ["active", "active"]
