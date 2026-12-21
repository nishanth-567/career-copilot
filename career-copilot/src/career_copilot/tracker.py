"""
Application Tracker - SQLite-backed application log.

Records: job, date applied, résumé version, status, notes, ledger links.
Commands: add, update, list.
Never submits applications.
"""

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime
from typing import Any

from .config import get_config
from .models import Application, ApplicationStatus


class ApplicationTracker:
    """Tracks job applications with status and résumé version."""

    def __init__(self, db_path: str | None = None):
        self.config = get_config()
        self.db_path = db_path or self.config.tracker.db_path
        self._init_db()

    def _init_db(self) -> None:
        """Initialize database schema."""
        with self._get_conn() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS applications (
                    id TEXT PRIMARY KEY,
                    job_id TEXT NOT NULL,
                    date_applied TEXT NOT NULL,
                    resume_file TEXT,
                    resume_version TEXT,
                    job_type TEXT,
                    status TEXT NOT NULL,
                    notes TEXT DEFAULT '',
                    ledger_ids TEXT DEFAULT '',
                    portal TEXT,
                    autofill_run_id TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_app_job ON applications(job_id)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_app_date ON applications(date_applied)
            """)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(applications)")}
            for name in ("resume_version", "job_type"):
                if name not in columns:
                    conn.execute(f"ALTER TABLE applications ADD COLUMN {name} TEXT")

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def add_application(
        self,
        job_id: str,
        resume_file: str | None = None,
        status: ApplicationStatus = ApplicationStatus.SAVED,
        notes: str = "",
        ledger_ids: list[str] | None = None,
        portal: str | None = None,
        autofill_run_id: str | None = None,
        resume_version: str | None = None,
        job_type: str | None = None,
    ) -> Application:
        """Add a new application record."""
        app_id = f"app_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        now = datetime.utcnow().isoformat()

        app = Application(
            id=app_id,
            job_id=job_id,
            date_applied=datetime.utcnow(),
            resume_file=resume_file,
            resume_version=resume_version,
            job_type=job_type,
            status=status,
            notes=notes,
            ledger_ids=ledger_ids or [],
            portal=portal,
            autofill_run_id=autofill_run_id,
        )

        with self._get_conn() as conn:
            conn.execute("""
                INSERT INTO applications (
                    id, job_id, date_applied, resume_file, status,
                        notes, ledger_ids, portal, autofill_run_id, resume_version, job_type,
                    created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                app.id,
                app.job_id,
                app.date_applied.isoformat(),
                app.resume_file,
                app.status.value,
                app.notes,
                ",".join(app.ledger_ids),
                app.portal,
                app.autofill_run_id,
                app.resume_version,
                app.job_type,
                now,
                now,
            ))

        return app

    def update_application(
        self,
        app_id: str,
        status: ApplicationStatus | None = None,
        notes: str | None = None,
        resume_file: str | None = None,
        resume_version: str | None = None,
        job_type: str | None = None,
    ) -> Application | None:
        """Update an existing application."""
        with self._get_conn() as conn:
            # Get current
            row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
            if not row:
                return None

            # Build updates
            updates = []
            params = []

            if status is not None:
                updates.append("status = ?")
                params.append(status.value)
            if notes is not None:
                updates.append("notes = ?")
                params.append(notes)
            if resume_file is not None:
                updates.append("resume_file = ?")
                params.append(resume_file)
            if resume_version is not None:
                updates.append("resume_version = ?")
                params.append(resume_version)
            if job_type is not None:
                updates.append("job_type = ?")
                params.append(job_type)

            if not updates:
                return self._row_to_app(row)

            updates.append("updated_at = ?")
            params.append(datetime.utcnow().isoformat())
            params.append(app_id)

            conn.execute(f"UPDATE applications SET {', '.join(updates)} WHERE id = ?", params)

            # Return updated
            row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
            return self._row_to_app(row)

    def get_application(self, app_id: str) -> Application | None:
        """Get application by ID."""
        with self._get_conn() as conn:
            row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
            if row:
                return self._row_to_app(row)
            return None

    def get_applications_for_job(self, job_id: str) -> list[Application]:
        """Get all applications for a job."""
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM applications WHERE job_id = ? ORDER BY date_applied DESC",
                (job_id,)
            ).fetchall()
            return [self._row_to_app(row) for row in rows]

    def list_applications(
        self,
        status: ApplicationStatus | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[Application]:
        """List applications with optional status filter."""
        with self._get_conn() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM applications WHERE status = ? ORDER BY date_applied DESC LIMIT ? OFFSET ?",
                    (status.value, limit, offset)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM applications ORDER BY date_applied DESC LIMIT ? OFFSET ?",
                    (limit, offset)
                ).fetchall()
            return [self._row_to_app(row) for row in rows]

    def get_stats(self) -> dict[str, Any]:
        """Get application statistics."""
        with self._get_conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM applications").fetchone()[0]
            by_status = dict(conn.execute("""
                SELECT status, COUNT(*) FROM applications GROUP BY status
            """).fetchall())
            by_portal = dict(conn.execute("""
                SELECT portal, COUNT(*) FROM applications WHERE portal IS NOT NULL GROUP BY portal
            """).fetchall())
            return {
                "total": total,
                "by_status": by_status,
                "by_portal": by_portal,
            }

    def _row_to_app(self, row: sqlite3.Row) -> Application:
        """Convert database row to Application."""
        return Application(
            id=row["id"],
            job_id=row["job_id"],
            date_applied=datetime.fromisoformat(row["date_applied"]),
            resume_file=row["resume_file"],
            resume_version=row["resume_version"],
            job_type=row["job_type"],
            status=ApplicationStatus(row["status"]),
            notes=row["notes"],
            ledger_ids=row["ledger_ids"].split(",") if row["ledger_ids"] else [],
            portal=row["portal"],
            autofill_run_id=row["autofill_run_id"],
        )
