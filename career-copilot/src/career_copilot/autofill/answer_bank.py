"""
Answer Bank - manages canonical answers for repeated form questions.
Integrates with Consistency Ledger.
"""

from typing import Any
from ..config import get_config
from ..ledger import ConsistencyLedger
from ..guard import TruthGuard
from ..models import Fact


class AnswerBank:
    """Stores and retrieves canonical answers for form questions."""

    def __init__(self):
        self.config = get_config()
        self.consistency_ledger = ConsistencyLedger()
        self._guard: TruthGuard | None = None

    def set_guard(self, guard: TruthGuard) -> None:
        """Set Truth Guard for verifying drafted answers."""
        self._guard = guard

    def get_answer(self, key: str) -> str | None:
        """Get canonical answer for a question key."""
        canonical = self.consistency_ledger.get_canonical(key)
        return canonical.value if canonical else None

    def set_answer(self, key: str, value: str, application_id: str, verified: bool = False) -> bool:
        """
        Set canonical answer.

        Returns True if this is a new answer or changed from previous.
        """
        from datetime import datetime
        from ..models import CanonicalAnswer

        answer = CanonicalAnswer(
            key=key,
            value=value,
            source_application=application_id,
            date=datetime.utcnow(),
            verified=verified,
        )

        return self.consistency_ledger.set_canonical(answer)

    def draft_answer(
        self,
        question: str,
        profile_facts: list[Fact],
        fact_ids: list[str],
    ) -> tuple[str, bool]:
        """
        Draft an answer for an unseen question using profile facts.

        Returns: (answer_text, passed_truth_guard)
        """
        # In practice, this would use an LLM to draft from facts
        # For now, return a structured response
        relevant_facts = [f for f in profile_facts if f.id in fact_ids]
        if not relevant_facts:
            return "Insufficient profile facts to answer this question.", False

        # Simple template-based drafting
        fact_texts = [f.text for f in relevant_facts]
        drafted = f"Based on my experience: {'; '.join(fact_texts)}"

        # Verify through Truth Guard if available
        if self._guard:
            result = self._guard.verify(drafted, fact_ids, "form_answer")
            return drafted, result.final_status == "accepted"

        return drafted, True

    def check_consistency(self, key: str, value: str, application_id: str) -> tuple[bool, str | None]:
        """Check if answer is consistent with canonical."""
        return self.consistency_ledger.check_consistency(key, value, application_id)

    def get_all_canonical(self) -> dict[str, str]:
        """Get all canonical answers as key->value dict."""
        return {k: v.value for k, v in self.consistency_ledger.get_all_canonical().items()}

    def get_contradictions(self) -> list[dict]:
        """Get all detected contradictions."""
        return self.consistency_ledger.get_contradictions()