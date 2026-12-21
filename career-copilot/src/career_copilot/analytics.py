"""Outcome analytics over locally tracked applications.

Counts applications, responses, interviews, offers by job type, résumé version, portal.
Plain warning: small samples cannot support conclusions.
"""

import csv
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from collections.abc import Callable

from .models import Application
from .tracker import ApplicationStatus, ApplicationTracker


class OutcomeAnalytics:
    """Analyzes application outcomes."""

    @staticmethod
    def _outcome_counts(applications: list[Application]) -> dict[str, int]:
        return {
            "applications": len(applications),
            "responses": sum(
                app.status in {
                    ApplicationStatus.ASSESSMENT,
                    ApplicationStatus.INTERVIEW,
                    ApplicationStatus.OFFER,
                    ApplicationStatus.REJECTED,
                }
                for app in applications
            ),
            "interviews": sum(
                app.status in {ApplicationStatus.INTERVIEW, ApplicationStatus.OFFER}
                for app in applications
            ),
            "offers": sum(app.status == ApplicationStatus.OFFER for app in applications),
        }

    @staticmethod
    def _group_outcomes(
        applications: list[Application],
        key_getter: Callable[[Application], str],
    ) -> dict[str, dict[str, int]]:
        groups: dict[str, list[Application]] = defaultdict(list)
        for application in applications:
            groups[key_getter(application)].append(application)
        return {key: OutcomeAnalytics._outcome_counts(group) for key, group in groups.items()}

    def __init__(self, tracker: ApplicationTracker | None = None):
        self.tracker = tracker or ApplicationTracker()

    def get_summary(self, days: int | None = None) -> dict[str, Any]:
        """Get overall application summary."""
        apps = self.tracker.list_applications(limit=10000)

        if days is not None:
            if days < 1:
                raise ValueError("days must be at least 1")
            cutoff = datetime.utcnow() - timedelta(days=days)
            apps = [a for a in apps if a.date_applied >= cutoff]

        total = len(apps)
        if total == 0:
            return {"total": 0, "message": "No applications recorded"}

        by_status = Counter(a.status.value for a in apps)
        by_portal = self._group_outcomes(apps, lambda app: app.portal or "unknown")

        # Response rate
        submitted = [a for a in apps if a.status != ApplicationStatus.SAVED]
        responded = sum(
            1 for a in submitted
            if a.status in {
                ApplicationStatus.ASSESSMENT,
                ApplicationStatus.INTERVIEW,
                ApplicationStatus.OFFER,
                ApplicationStatus.REJECTED,
            }
        )
        response_rate = responded / len(submitted) if submitted else 0

        # Interview rate
        interviewed = sum(1 for a in apps if a.status in (
            ApplicationStatus.INTERVIEW, ApplicationStatus.OFFER
        ))
        interview_rate = interviewed / total if total > 0 else 0

        # Offer rate
        offers = sum(1 for a in apps if a.status == ApplicationStatus.OFFER)
        offer_rate = offers / total if total > 0 else 0

        return {
            "total_applications": total,
            "by_status": dict(by_status),
            "by_portal": by_portal,
            "by_job_type": self.get_by_job_type(apps),
            "by_resume_version": self.get_by_resume_version(apps),
            "response_rate": round(response_rate, 4),
            "interview_rate": round(interview_rate, 4),
            "offer_rate": round(offer_rate, 4),
            "period_days": days,
            "warning": "Small sample sizes cannot support statistical conclusions. "
                       "These numbers show direction only.",
        }

    def get_by_resume_version(
        self,
        applications: list[Application] | None = None,
    ) -> dict[str, Any]:
        """Group by the explicit résumé version recorded with each application."""
        apps = applications if applications is not None else self.tracker.list_applications(limit=10000)
        return self._group_outcomes(apps, lambda app: app.resume_version or "unknown")

    def get_by_job_type(
        self,
        applications: list[Application] | None = None,
    ) -> dict[str, Any]:
        """Group by the explicit job type recorded with each application."""
        apps = applications if applications is not None else self.tracker.list_applications(limit=10000)
        return self._group_outcomes(apps, lambda app: app.job_type or "unknown")

    def export_csv(self, path: str | Path) -> None:
        """Export applications to CSV for external analysis."""
        apps = self.tracker.list_applications(limit=10000)

        with Path(path).open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "application_id", "job_id", "job_type", "date_applied", "status",
                "portal", "resume_version", "resume_file", "notes", "ledger_ids",
            ])
            for app in apps:
                writer.writerow([
                    app.id, app.job_id, app.job_type or "", app.date_applied.isoformat(),
                    app.status.value, app.portal or "", app.resume_version or "",
                    app.resume_file or "", app.notes, ";".join(app.ledger_ids),
                ])
