"""
Claim Ledger and Consistency Ledger - SQLite-backed audit trails.

Claim Ledger: Every item sent anywhere (resume, cover letter, form answer) gets an entry.
Consistency Ledger: Canonical answers to repeated form questions, flags contradictions.
"""

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from .config import get_config
from .models import AutofillRun, CanonicalAnswer, FormSnapshot, LedgerEntry


class ClaimLedger:
    """Append-only claim ledger for audit trail."""

    def __init__(self, db_path: str | None = None):
        self.config = get_config()
        self.db_path = db_path or self.config.ledger.db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS claim_ledger (
                    id TEXT PRIMARY KEY,
                    item_text TEXT NOT NULL,
                    item_type TEXT NOT NULL,
                    fact_ids TEXT NOT NULL,
                    layer_verdicts TEXT NOT NULL,
                    final_status TEXT NOT NULL,
                    model_name TEXT NOT NULL,
                    model_version TEXT NOT NULL,
                    profile_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    job_id TEXT,
                    portal TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_job ON claim_ledger(job_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_date ON claim_ledger(created_at)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_ledger_profile_hash ON claim_ledger(profile_hash)
            """)

    @contextmanager
    def _get_conn(self):
        """Get database connection with row factory."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def add_entry(self, entry: LedgerEntry) -> None:
        """Add a ledger entry."""
        with self._get_conn() as conn:
            conn.execute("""
                INSERT INTO claim_ledger (
                    id, item_text, item_type, fact_ids, layer_verdicts,
                    final_status, model_name, model_version, profile_hash,
                    created_at, job_id, portal
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                entry.id,
                entry.item_text,
                entry.item_type,
                json.dumps(entry.fact_ids),  # Store as JSON
                json.dumps(entry.layer_verdicts),
                entry.final_status,
                entry.model_name,
                entry.model_version,
                entry.profile_hash,
                entry.created_at.isoformat(),
                entry.job_id,
                entry.portal,
            ))

    def get_entry(self, entry_id: str) -> LedgerEntry | None:
        """Retrieve a ledger entry by ID."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM claim_ledger WHERE id = ?", (entry_id,)
            ).fetchone()
            if row:
                return self._row_to_entry(row)
            return None

    def get_entries_for_job(self, job_id: str) -> list[LedgerEntry]:
        """Get all ledger entries for a job."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM claim_ledger WHERE job_id = ? ORDER BY created_at",
                (job_id,)
            ).fetchall()
            return [self._row_to_entry(row) for row in rows]

    def get_entries_by_profile_hash(self, profile_hash: str) -> list[LedgerEntry]:
        """Get all entries for a specific profile version."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM claim_ledger WHERE profile_hash = ? ORDER BY created_at",
                (profile_hash,)
            ).fetchall()
            return [self._row_to_entry(row) for row in rows]

    def replay_against_guard(
        self,
        profile_hash: str,
        guard: Any,  # TruthGuard instance
    ) -> list[tuple[LedgerEntry, Any]]:  # GuardResult
        """Replay old entries against current Truth Guard."""
        entries = self.get_entries_by_profile_hash(profile_hash)
        results = []
        for entry in entries:
            # Re-verify with current guard
            result = guard.verify(entry.item_text, entry.fact_ids, entry.item_type)
            results.append((entry, result))
        return results

    def cleanup_old_entries(self, retention_days: int | None = None) -> int:
        """Delete entries older than retention period."""
        retention = retention_days or self.config.ledger.retention_days
        cutoff = datetime.utcnow().replace(day=datetime.utcnow().day - retention)
        with self._get_conn() as conn:
            cursor = conn.execute(
                "DELETE FROM claim_ledger WHERE created_at < ?",
                (cutoff.isoformat(),)
            )
            return cursor.rowcount

    def get_stats(self) -> dict[str, Any]:
        """Get ledger statistics."""
        with self._get_conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM claim_ledger").fetchone()[0]
            by_status = dict(conn.execute("""
                SELECT final_status, COUNT(*) FROM claim_ledger GROUP BY final_status
            """).fetchall())
            by_type = dict(conn.execute("""
                SELECT item_type, COUNT(*) FROM claim_ledger GROUP BY item_type
            """).fetchall())
            return {
                "total_entries": total,
                "by_status": by_status,
                "by_type": by_type,
            }

    def _row_to_entry(self, row: sqlite3.Row) -> LedgerEntry:
        """Convert database row to LedgerEntry."""
        import json
        return LedgerEntry(
            id=row["id"],
            item_text=row["item_text"],
            item_type=row["item_type"],
            fact_ids=json.loads(row["fact_ids"]) if row["fact_ids"] else [],
            layer_verdicts=json.loads(row["layer_verdicts"]) if row["layer_verdicts"] else {},
            final_status=row["final_status"],
            model_name=row["model_name"],
            model_version=row["model_version"],
            profile_hash=row["profile_hash"],
            created_at=datetime.fromisoformat(row["created_at"]),
            job_id=row["job_id"],
            portal=row["portal"],
        )


class ConsistencyLedger:
    """Tracks canonical answers and flags contradictions across applications."""

    def __init__(self, db_path: str | None = None):
        self.config = get_config()
        self.db_path = db_path or self.config.consistency.db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS canonical_answers (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    source_application TEXT NOT NULL,
                    date TEXT NOT NULL,
                    verified INTEGER DEFAULT 0
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS answer_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    application_id TEXT NOT NULL,
                    date TEXT NOT NULL,
                    flagged_contradiction INTEGER DEFAULT 0
                )
            """)

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def get_canonical(self, key: str) -> CanonicalAnswer | None:
        """Get canonical answer for a key."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM canonical_answers WHERE key = ?", (key,)
            ).fetchone()
            if row:
                return CanonicalAnswer(
                    key=row["key"],
                    value=row["value"],
                    source_application=row["source_application"],
                    date=datetime.fromisoformat(row["date"]),
                    verified=bool(row["verified"]),
                )
            return None

    def set_canonical(self, answer: CanonicalAnswer) -> bool:
        """Set or update canonical answer. Returns True if new/changed."""
        existing = self.get_canonical(answer.key)
        is_new = existing is None
        is_changed = bool(existing and existing.value != answer.value)

        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO canonical_answers (key, value, source_application, date, verified)
                VALUES (?, ?, ?, ?, ?)
            """, (
                answer.key,
                answer.value,
                answer.source_application,
                answer.date.isoformat(),
                int(answer.verified),
            ))

            # Record in history
            conn.execute("""
                INSERT INTO answer_history (key, value, application_id, date, flagged_contradiction)
                VALUES (?, ?, ?, ?, ?)
            """, (
                answer.key,
                answer.value,
                answer.source_application,
                answer.date.isoformat(),
                int(is_changed and not is_new),
            ))

        return is_new or is_changed

    def check_consistency(self, key: str, value: str, application_id: str) -> tuple[bool, str | None]:
        """
        Check if a new answer is consistent with canonical.

        Returns: (is_consistent, warning_message)
        """
        canonical = self.get_canonical(key)
        if canonical is None:
            return True, None

        if canonical.value != value:
            # Record the contradiction in history
            from datetime import datetime
            with self._get_conn() as conn:
                conn.execute("""
                    INSERT INTO answer_history (key, value, application_id, date, flagged_contradiction)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    key,
                    value,
                    application_id,
                    datetime.utcnow().isoformat(),
                    1,  # flagged_contradiction = True
                ))
            return False, (
                f"Contradiction detected for '{key}': "
                f"canonical='{canonical.value}' vs new='{value}' "
                f"(from application {canonical.source_application})"
            )
        return True, None

    def get_all_canonical(self) -> dict[str, CanonicalAnswer]:
        """Get all canonical answers."""
        with self._get_conn() as conn:
            rows = conn.execute("SELECT * FROM canonical_answers").fetchall()
            return {
                row["key"]: CanonicalAnswer(
                    key=row["key"],
                    value=row["value"],
                    source_application=row["source_application"],
                    date=datetime.fromisoformat(row["date"]),
                    verified=bool(row["verified"]),
                )
                for row in rows
            }

    def get_contradictions(self) -> list[dict]:
        """Get all flagged contradictions."""
        with self._get_conn() as conn:
            rows = conn.execute("""
                SELECT * FROM answer_history WHERE flagged_contradiction = 1
                ORDER BY date DESC
            """).fetchall()
            return [dict(row) for row in rows]


class FormSnapshotStore:
    """Stores form structure snapshots for drift detection."""

    def __init__(self, db_path: str | None = None):
        self.config = get_config()
        self.db_path = db_path or self.config.paths.data_dir + "/forms.db"
        self._init_db()

    def _init_db(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS form_snapshots (
                    id TEXT PRIMARY KEY,
                    portal TEXT NOT NULL,
                    form_id TEXT NOT NULL,
                    fields TEXT NOT NULL,
                    captured_at TEXT NOT NULL,
                    url TEXT NOT NULL,
                    page_hash TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_form_portal ON form_snapshots(portal, form_id)
            """)

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_snapshot(self, snapshot: FormSnapshot) -> None:
        """Save a form snapshot."""
        with self._get_conn() as conn:
            conn.execute("""
                INSERT OR REPLACE INTO form_snapshots (id, portal, form_id, fields, captured_at, url, page_hash)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                snapshot.id,
                snapshot.portal,
                snapshot.form_id,
                json.dumps(snapshot.fields),
                snapshot.captured_at.isoformat(),
                snapshot.url,
                snapshot.page_hash,
            ))

    def get_latest_snapshot(self, portal: str, form_id: str) -> FormSnapshot | None:
        """Get the most recent snapshot for a portal/form."""
        with self._get_conn() as conn:
            row = conn.execute("""
                SELECT * FROM form_snapshots
                WHERE portal = ? AND form_id = ?
                ORDER BY captured_at DESC LIMIT 1
            """, (portal, form_id)).fetchone()
            if row:
                return FormSnapshot(
                    id=row["id"],
                    portal=row["portal"],
                    form_id=row["form_id"],
                    fields=json.loads(row["fields"]),
                    captured_at=datetime.fromisoformat(row["captured_at"]),
                    url=row["url"],
                    page_hash=row["page_hash"],
                )
            return None

    def compare_snapshots(self, old: FormSnapshot, new: FormSnapshot) -> dict:
        """Compare two snapshots for drift detection."""
        old_fields = {f.get("name") or f.get("label"): f for f in old.fields}
        new_fields = {f.get("name") or f.get("label"): f for f in new.fields}

        added = set(new_fields.keys()) - set(old_fields.keys())
        removed = set(old_fields.keys()) - set(new_fields.keys())
        changed = []

        for key in set(old_fields.keys()) & set(new_fields.keys()):
            if old_fields[key] != new_fields[key]:
                changed.append({
                    "field": key,
                    "old": old_fields[key],
                    "new": new_fields[key],
                })

        return {
            "added": list(added),
            "removed": list(removed),
            "changed": changed,
            "significant_change": len(added) + len(removed) + len(changed) > 0,
        }


class AutofillRunStore:
    """Stores autofill run records."""

    def __init__(self, db_path: str | None = None):
        self.config = get_config()
        self.db_path = db_path or self.config.paths.data_dir + "/autofill_runs.db"
        self._init_db()

    def _init_db(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS autofill_runs (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    portal TEXT NOT NULL,
                    fields_filled TEXT NOT NULL,
                    fields_skipped TEXT NOT NULL,
                    confidence REAL NOT NULL,
                    screenshot_path TEXT,
                    approved INTEGER DEFAULT 0,
                    created_at TEXT NOT NULL,
                    ledger_ids TEXT NOT NULL
                )
            """)

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def save_run(self, run: AutofillRun) -> None:
        """Save an autofill run."""
        with self._get_conn() as conn:
            conn.execute("""
                INSERT INTO autofill_runs (
                    id, job_id, portal, fields_filled, fields_skipped,
                    confidence, screenshot_path, approved, created_at, ledger_ids
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                run.id,
                run.job_id,
                run.portal,
                json.dumps(run.fields_filled),
                json.dumps(run.fields_skipped),
                run.confidence,
                run.screenshot_path,
                int(run.approved),
                run.created_at.isoformat(),
                ",".join(run.ledger_ids),
            ))

    def get_run(self, run_id: str) -> AutofillRun | None:
        """Get an autofill run by ID."""
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM autofill_runs WHERE id = ?", (run_id,)
            ).fetchone()
            if row:
                return AutofillRun(
                    id=row["id"],
                    job_id=row["job_id"],
                    portal=row["portal"],
                    fields_filled=json.loads(row["fields_filled"]),
                    fields_skipped=json.loads(row["fields_skipped"]),
                    confidence=row["confidence"],
                    screenshot_path=row["screenshot_path"],
                    approved=bool(row["approved"]),
                    created_at=datetime.fromisoformat(row["created_at"]),
                    ledger_ids=row["ledger_ids"].split(",") if row["ledger_ids"] else [],
                )
            return None

    def get_runs_for_job(self, job_id: str) -> list[AutofillRun]:
        """Get all autofill runs for a job."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM autofill_runs WHERE job_id = ? ORDER BY created_at DESC",
                (job_id,)
            ).fetchall()
            return [
                AutofillRun(
                    id=row["id"],
                    job_id=row["job_id"],
                    portal=row["portal"],
                    fields_filled=json.loads(row["fields_filled"]),
                    fields_skipped=json.loads(row["fields_skipped"]),
                    confidence=row["confidence"],
                    screenshot_path=row["screenshot_path"],
                    approved=bool(row["approved"]),
                    created_at=datetime.fromisoformat(row["created_at"]),
                    ledger_ids=row["ledger_ids"].split(",") if row["ledger_ids"] else [],
                )
                for row in rows
            ]
