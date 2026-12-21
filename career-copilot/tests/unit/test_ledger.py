"""
Unit tests for claim ledger and consistency ledger.
"""

import pytest
from datetime import datetime
from career_copilot.models import LedgerEntry, CanonicalAnswer, FormSnapshot
from career_copilot.ledger import ClaimLedger, ConsistencyLedger, FormSnapshotStore


class TestClaimLedger:
    """Test claim ledger."""

    @pytest.fixture
    def ledger(self, tmp_path):
        db_path = tmp_path / "test_ledger.db"
        return ClaimLedger(str(db_path))

    @pytest.fixture
    def sample_entry(self):
        return LedgerEntry(
            id="le_test_001",
            item_text="Built a REST API with FastAPI",
            item_type="bullet",
            fact_ids=["proj.test.01"],
            layer_verdicts={"structure": "passed", "rules": "passed", "judge": "passed"},
            final_status="accepted",
            model_name="gpt-4o-mini",
            model_version="2024-07-18",
            profile_hash="abc123",
            created_at=datetime.utcnow(),
            job_id="job_test",
            portal=None,
        )

    def test_add_and_get_entry(self, ledger, sample_entry):
        ledger.add_entry(sample_entry)
        retrieved = ledger.get_entry(sample_entry.id)
        assert retrieved is not None
        assert retrieved.item_text == sample_entry.item_text
        assert retrieved.fact_ids == sample_entry.fact_ids

    def test_get_entries_for_job(self, ledger, sample_entry):
        ledger.add_entry(sample_entry)
        entries = ledger.get_entries_for_job("job_test")
        assert len(entries) == 1
        assert entries[0].id == sample_entry.id

    def test_get_entries_by_profile_hash(self, ledger, sample_entry):
        ledger.add_entry(sample_entry)
        entries = ledger.get_entries_by_profile_hash("abc123")
        assert len(entries) == 1

    def test_get_stats(self, ledger, sample_entry):
        ledger.add_entry(sample_entry)
        stats = ledger.get_stats()
        assert stats["total_entries"] == 1
        assert stats["by_status"]["accepted"] == 1
        assert stats["by_type"]["bullet"] == 1


class TestConsistencyLedger:
    """Test consistency ledger."""

    @pytest.fixture
    def cl(self, tmp_path):
        db_path = tmp_path / "test_consistency.db"
        return ConsistencyLedger(str(db_path))

    def test_set_and_get_canonical(self, cl):
        from datetime import datetime
        answer = CanonicalAnswer(
            key="graduation_year",
            value="2026",
            source_application="app_001",
            date=datetime.utcnow(),
            verified=True,
        )
        is_new = cl.set_canonical(answer)
        assert is_new is True

        retrieved = cl.get_canonical("graduation_year")
        assert retrieved is not None
        assert retrieved.value == "2026"

    def test_check_consistency_match(self, cl):
        from datetime import datetime
        answer = CanonicalAnswer(
            key="cgpa",
            value="8.5",
            source_application="app_001",
            date=datetime.utcnow(),
        )
        cl.set_canonical(answer)

        consistent, warning = cl.check_consistency("cgpa", "8.5", "app_002")
        assert consistent is True
        assert warning is None

    def test_check_consistency_mismatch(self, cl):
        from datetime import datetime
        answer = CanonicalAnswer(
            key="cgpa",
            value="8.5",
            source_application="app_001",
            date=datetime.utcnow(),
        )
        cl.set_canonical(answer)

        consistent, warning = cl.check_consistency("cgpa", "9.0", "app_002")
        assert consistent is False
        assert "Contradiction" in warning
        assert "8.5" in warning
        assert "9.0" in warning

    def test_get_contradictions(self, cl):
        from datetime import datetime
        answer = CanonicalAnswer(
            key="cgpa",
            value="8.5",
            source_application="app_001",
            date=datetime.utcnow(),
        )
        cl.set_canonical(answer)
        cl.check_consistency("cgpa", "9.0", "app_002")  # This flags contradiction

        contradictions = cl.get_contradictions()
        assert len(contradictions) == 1
        assert contradictions[0]["key"] == "cgpa"


class TestFormSnapshotStore:
    """Test form snapshot store."""

    @pytest.fixture
    def store(self, tmp_path):
        db_path = tmp_path / "test_forms.db"
        return FormSnapshotStore(str(db_path))

    @pytest.fixture
    def sample_snapshot(self):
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

    def test_save_and_get_snapshot(self, store, sample_snapshot):
        store.save_snapshot(sample_snapshot)
        retrieved = store.get_latest_snapshot("greenhouse", "form_123")
        assert retrieved is not None
        assert retrieved.portal == "greenhouse"
        assert retrieved.form_id == "form_123"
        assert len(retrieved.fields) == 2

    def test_compare_snapshots_no_change(self, store, sample_snapshot):
        store.save_snapshot(sample_snapshot)
        comparison = store.compare_snapshots(sample_snapshot, sample_snapshot)
        assert comparison["significant_change"] is False
        assert len(comparison["added"]) == 0
        assert len(comparison["removed"]) == 0
        assert len(comparison["changed"]) == 0

    def test_compare_snapshots_with_change(self, store, sample_snapshot):
        store.save_snapshot(sample_snapshot)
        # Modified snapshot
        modified = FormSnapshot(
            id="snap_002",
            portal="greenhouse",
            form_id="form_123",
            fields=[
                {"name": "name", "label": "Full Name", "type": "text", "required": True},
                {"name": "email", "label": "Email", "type": "email", "required": True},
                {"name": "phone", "label": "Phone", "type": "tel", "required": False},  # Added
            ],
            captured_at=datetime.utcnow(),
            url="https://boards.greenhouse.io/test/jobs/123",
            page_hash="def456",
        )
        comparison = store.compare_snapshots(sample_snapshot, modified)
        assert comparison["significant_change"] is True
        assert "phone" in comparison["added"]