"""
Unit tests for drift detection.
"""

import pytest
from datetime import datetime
from career_copilot.autofill.drift import DriftDetector
from career_copilot.autofill.adapters.base import FormField
from career_copilot.ledger import FormSnapshotStore
from career_copilot.models import FormSnapshot


class TestDriftDetector:
    """Test drift detection."""

    @pytest.fixture
    def store(self, tmp_path):
        db_path = tmp_path / "test_forms.db"
        return FormSnapshotStore(str(db_path))

    @pytest.fixture
    def detector(self, store):
        return DriftDetector(snapshot_store=store)

    @pytest.fixture
    def base_snapshot(self):
        return FormSnapshot(
            id="snap_001",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="abc123",
        )

    def test_no_drift_on_first_run(self, detector, base_snapshot):
        result = detector.check_drift("greenhouse", base_snapshot)
        assert result["significant_change"] is False
        assert result["reason"] == "No baseline snapshot"

    def test_no_drift_same_structure(self, detector, store, base_snapshot):
        store.save_snapshot(base_snapshot)
        result = detector.check_drift("greenhouse", base_snapshot)
        assert result["significant_change"] is False
        assert result["total_changes"] == 0

    def test_drift_detects_added_field(self, detector, store, base_snapshot):
        store.save_snapshot(base_snapshot)
        modified = FormSnapshot(
            id="snap_002",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "phone", "label": "Phone", "type": "tel", "required": False},
                {"name": "address", "label": "Address", "type": "text", "required": False},
                {"name": "linkedin", "label": "LinkedIn", "type": "url", "required": False},
                {"name": "github", "label": "GitHub", "type": "url", "required": False},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="def456",
        )
        result = detector.check_drift("greenhouse", modified)
        assert result["significant_change"] is True
        assert "phone" in result["added"]

    def test_drift_detects_removed_field(self, detector, store, base_snapshot):
        # Start with a snapshot with many fields
        full_snapshot = FormSnapshot(
            id="snap_001",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "phone", "label": "Phone", "type": "tel", "required": False},
                {"name": "address", "label": "Address", "type": "text", "required": False},
                {"name": "linkedin", "label": "LinkedIn", "type": "url", "required": False},
                {"name": "github", "label": "GitHub", "type": "url", "required": False},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="abc123",
        )
        store.save_snapshot(full_snapshot)
        
        # Remove 4 fields
        modified = FormSnapshot(
            id="snap_002",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="def456",
        )
        result = detector.check_drift("greenhouse", modified)
        assert result["significant_change"] is True
        assert "phone" in result["removed"]

    def test_drift_detects_changed_field(self, detector, store, base_snapshot):
        # Start with a snapshot with many fields
        full_snapshot = FormSnapshot(
            id="snap_001",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "phone", "label": "Phone", "type": "tel", "required": False},
                {"name": "address", "label": "Address", "type": "text", "required": False},
                {"name": "linkedin", "label": "LinkedIn", "type": "url", "required": False},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="abc123",
        )
        store.save_snapshot(full_snapshot)
        
        # Change 4 fields (exceeds max_field_changes=3)
        modified = FormSnapshot(
            id="snap_002",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email Address", "type": "email", "required": True},
                {"name": "phone", "label": "Phone Number", "type": "tel", "required": False},
                {"name": "address", "label": "Home Address", "type": "text", "required": False},
                {"name": "linkedin", "label": "LinkedIn Profile", "type": "url", "required": False},
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="def456",
        )
        result = detector.check_drift("greenhouse", modified)
        assert result["significant_change"] is True
        assert len(result["changed"]) >= 2