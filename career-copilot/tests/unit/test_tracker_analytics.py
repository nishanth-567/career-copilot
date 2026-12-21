import sqlite3

from career_copilot.analytics import OutcomeAnalytics
from career_copilot.models import ApplicationStatus
from career_copilot.tracker import ApplicationTracker


def test_tracker_persists_explicit_job_type_and_resume_version(tmp_path):
    tracker = ApplicationTracker(str(tmp_path / "tracker.db"))
    application = tracker.add_application(
        job_id="opaque-id",
        status=ApplicationStatus.APPLIED,
        job_type="internship",
        resume_version="resume-2026-12",
    )

    retrieved = tracker.get_application(application.id)

    assert retrieved.job_type == "internship"
    assert retrieved.resume_version == "resume-2026-12"


def test_tracker_migrates_existing_application_table(tmp_path):
    database = tmp_path / "old-tracker.db"
    with sqlite3.connect(database) as connection:
        connection.execute("""
            CREATE TABLE applications (
                id TEXT PRIMARY KEY, job_id TEXT NOT NULL, date_applied TEXT NOT NULL,
                resume_file TEXT, status TEXT NOT NULL, notes TEXT DEFAULT '',
                ledger_ids TEXT DEFAULT '', portal TEXT, autofill_run_id TEXT,
                created_at TEXT NOT NULL, updated_at TEXT NOT NULL
            )
        """)

    tracker = ApplicationTracker(str(database))
    application = tracker.add_application(job_id="legacy-job")

    assert application.resume_version is None
    assert application.job_type is None


def test_analytics_groups_by_recorded_values_not_job_id_guessing(tmp_path):
    tracker = ApplicationTracker(str(tmp_path / "tracker.db"))
    tracker.add_application(
        "job_with_ambiguous_parts",
        status=ApplicationStatus.APPLIED,
        job_type="internship",
        resume_version="v1",
    )
    tracker.add_application(
        "another_opaque_id",
        status=ApplicationStatus.OFFER,
        job_type="full_time",
        resume_version="v2",
    )

    summary = OutcomeAnalytics(tracker).get_summary()

    assert summary["by_job_type"]["internship"]["applications"] == 1
    assert summary["by_resume_version"]["v2"]["offers"] == 1
    assert summary["response_rate"] == 0.5
    assert "warning" in summary
