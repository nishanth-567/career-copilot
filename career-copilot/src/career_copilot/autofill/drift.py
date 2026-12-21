"""
Drift Detector - compares form snapshots to detect structural changes.
"""

from typing import Any
from ..config import get_config
from ..ledger import FormSnapshotStore
from ..models import FormSnapshot


class DriftDetector:
    """Detects form structure drift between runs."""

    def __init__(self, snapshot_store: FormSnapshotStore | None = None):
        self.config = get_config()
        self.snapshot_store = snapshot_store or FormSnapshotStore()

    def check_drift(self, portal: str, current_snapshot: FormSnapshot) -> dict[str, Any]:
        """
        Compare current snapshot with last known good snapshot.

        Returns drift analysis with significant_change flag.
        """
        # Get last snapshot
        last_snapshot = self.snapshot_store.get_latest_snapshot(portal, current_snapshot.form_id)

        if last_snapshot is None:
            # First run - no baseline
            return {
                "significant_change": False,
                "reason": "No baseline snapshot",
                "added": [],
                "removed": [],
                "changed": [],
            }

        # Compare
        comparison = self.snapshot_store.compare_snapshots(last_snapshot, current_snapshot)

        # Determine significance
        total_changes = len(comparison["added"]) + len(comparison["removed"]) + len(comparison["changed"])
        significant = total_changes > self.config.autofill.drift.max_field_changes

        return {
            "significant_change": significant,
            "total_changes": total_changes,
            "added": comparison["added"],
            "removed": comparison["removed"],
            "changed": comparison["changed"],
            "last_snapshot_date": last_snapshot.captured_at.isoformat(),
            "threshold": self.config.autofill.drift.max_field_changes,
        }

    def save_baseline(self, snapshot: FormSnapshot) -> None:
        """Save a snapshot as the new baseline."""
        self.snapshot_store.save_snapshot(snapshot)