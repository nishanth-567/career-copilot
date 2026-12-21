"""
Interview Preparation Agent - Phase 4 (optional).

When a job reaches interview stage, builds a plan from the posting and your evidence:
topics to revise, practice questions, mock-interview mode that scores answers against facts.
Reports weak topics across interviews.
"""

from typing import Any

from .defense import DefenseCard
from .guard import TruthGuard
from .models import Job, MatchResult, SkillEvidence


class InterviewPrepAgent:
    """Generates interview preparation plans."""

    def build_prep_plan(
        self,
        job: Job,
        match_result: MatchResult,
        skill_evidence: list[SkillEvidence],
        defense_cards: list[DefenseCard],
    ) -> dict[str, Any]:
        """
        Build interview preparation plan.

        Returns structured plan with topics, questions, and mock interview config.
        """
        # Identify weak areas (claimed/missing skills that are required)
        weak_skills = [
            rm.requirement for rm in match_result.per_requirement
            if rm.requirement_type == "required" and rm.evidence_level in ("claimed", "missing")
        ]

        # Strong skills to highlight
        strong_skills = [
            rm.matched_skill for rm in match_result.per_requirement
            if rm.evidence_level == "demonstrated" and rm.matched_skill
        ]

        # Topics to revise
        topics = self._generate_topics(job, weak_skills, strong_skills)

        # Practice questions
        practice_questions = self._generate_practice_questions(job, defense_cards, weak_skills)

        # Mock interview config
        mock_config = {
            "duration_minutes": 45,
            "question_types": ["behavioral", "technical", "project_deep_dive", "system_design"],
            "scoring": "fact_based",  # Score against your own facts
        }

        return {
            "job_id": job.id,
            "job_title": job.title,
            "company": job.company,
            "weak_skills": weak_skills,
            "strong_skills": strong_skills,
            "topics_to_revise": topics,
            "practice_questions": practice_questions,
            "mock_interview": mock_config,
            "defense_pack_summary": {
                "total_bullets": len(defense_cards),
                "thin_fact_bullets": sum(1 for c in defense_cards if c.thin_facts),
            },
        }

    def _generate_topics(
        self,
        job: Job,
        weak_skills: list[str],
        strong_skills: list[str],
    ) -> list[dict[str, Any]]:
        """Generate revision topics."""
        topics = []

        # Weak skill topics
        for skill in weak_skills[:5]:
            topics.append({
                "topic": skill,
                "priority": "high",
                "type": "gap",
                "suggested_resources": self._suggest_resources(skill),
            })

        # Strong skill refresh
        for skill in strong_skills[:3]:
            topics.append({
                "topic": skill,
                "priority": "medium",
                "type": "refresh",
                "suggested_resources": ["Your project documentation", "GitHub repo README"],
            })

        # Job-specific topics
        if "system design" in [s.lower() for s in job.required_skills + job.preferred_skills]:
            topics.append({
                "topic": "System Design",
                "priority": "high",
                "type": "job_specific",
                "suggested_resources": ["Designing Data-Intensive Applications", "System Design Primer"],
            })

        return topics

    def _generate_practice_questions(
        self,
        job: Job,
        defense_cards: list[DefenseCard],
        weak_skills: list[str],
    ) -> list[dict[str, Any]]:
        """Generate practice questions."""
        questions = []

        # From defense pack
        for card in defense_cards:
            for q in card.questions:
                questions.append({
                    "question": q,
                    "source": "defense_pack",
                    "has_draft_answer": True,
                })

        # Job-specific
        for skill in weak_skills[:3]:
            questions.append({
                "question": f"Explain your experience with {skill}.",
                "source": "skill_gap",
                "has_draft_answer": False,
                "note": "No demonstrated evidence - prepare honest answer about learning status",
            })

        # Behavioral
        questions.extend([
            {"question": "Tell me about a challenging project and how you overcame it.", "source": "behavioral", "has_draft_answer": True},
            {"question": "Describe a time you had to learn a new technology quickly.", "source": "behavioral", "has_draft_answer": True},
            {"question": "How do you handle competing priorities?", "source": "behavioral", "has_draft_answer": True},
        ])

        return questions

    def _suggest_resources(self, skill: str) -> list[str]:
        """Suggest learning resources for a skill."""
        resources = {
            "machine learning": ["Hands-On ML with Scikit-Learn, Keras & TensorFlow", "Coursera ML Course"],
            "deep learning": ["Deep Learning with Python", "Fast.ai Course"],
            "llm": ["LLM University (Cohere)", "Hugging Face Course"],
            "docker": ["Docker Docs", "Docker Deep Dive"],
            "kubernetes": ["Kubernetes Up & Running", "CKAD Prep"],
            "aws": ["AWS Certified Solutions Architect", "AWS Docs"],
            "system design": ["Designing Data-Intensive Applications", "System Design Primer (GitHub)"],
            "sql": ["SQL Performance Explained", "Use The Index, Luke"],
        }

        skill_lower = skill.lower()
        for key, res in resources.items():
            if key in skill_lower:
                return res

        return ["Official documentation", "Relevant GitHub awesome lists", "Recent blog posts"]

    def score_mock_answer(
        self,
        question: str,
        answer: str,
        profile_facts: list[Any],
        fact_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        """Check an answer against only the profile facts the user cites."""
        selected_ids = fact_ids or []
        fact_lookup = {fact.id: fact for fact in profile_facts}
        if not answer.strip():
            return {
                "question": question,
                "answer": answer,
                "fact_alignment": "unverified",
                "unsupported_claims": [],
                "suggestions": "Provide an answer before requesting fact review.",
            }
        if not selected_ids:
            return {
                "question": question,
                "answer": answer,
                "fact_alignment": "unverified",
                "unsupported_claims": [],
                "suggestions": "Cite one or more profile fact IDs with --fact-id before scoring.",
            }
        if any(fact_id not in fact_lookup for fact_id in selected_ids):
            return {
                "question": question,
                "answer": answer,
                "fact_alignment": "rejected",
                "unsupported_claims": ["Unknown profile fact ID"],
                "suggestions": "Use only fact IDs that exist in the verified profile.",
            }

        result = TruthGuard(profile_facts).verify(answer, selected_ids, "mock_interview_answer")
        return {
            "question": question,
            "answer": answer,
            "fact_alignment": result.final_status.value,
            "unsupported_claims": [result.unsupported_phrase] if result.unsupported_phrase else [],
            "layer_verdicts": {
                layer.value: verdict.value for layer, verdict in result.layer_results.items()
            },
            "suggestions": (
                "Review every flagged or rejected statement; the Truth Guard can miss unsupported claims."
                if result.final_status.value != "accepted"
                else "Check that the answer still reflects your own experience."
            ),
        }
