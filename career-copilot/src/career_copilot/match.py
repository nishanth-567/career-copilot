"""
Matching and Ranking - scores jobs against profile with explainable reasons.

Uses embedding similarity + exact match, weighted by evidence level and freshness.
Weights from config.yaml, tuned against labeled jobs.
"""

from typing import Any
from sentence_transformers import SentenceTransformer
import numpy as np

from .config import get_config
from .models import Job, MatchResult, RequirementMatch, SkillEvidence, SkillLevel
from .evidence import build_skill_evidence, normalize_skill


class Matcher:
    """Job matching and ranking engine."""

    def __init__(self):
        self.config = get_config()
        self._embedder: SentenceTransformer | None = None

    @property
    def embedder(self) -> SentenceTransformer:
        """Lazy-load embedding model."""
        if self._embedder is None:
            self._embedder = SentenceTransformer(
                self.config.embeddings.model,
                device=self.config.embeddings.device,
            )
        return self._embedder

    def match_job(
        self,
        job: Job,
        skill_evidence: list[SkillEvidence],
    ) -> MatchResult:
        """
        Match a job against skill evidence.

        Returns MatchResult with per-requirement scores and overall score.
        """
        matching_config = self.config.matching
        weights = matching_config.weights
        multipliers = matching_config.evidence_level_multipliers

        # Build skill lookup
        skill_lookup = {se.skill: se for se in skill_evidence}

        # Get all requirements
        all_requirements = []
        for req in job.required_skills:
            all_requirements.append((req, "required", weights["required_skill"]))
        for req in job.preferred_skills:
            all_requirements.append((req, "preferred", weights["preferred_skill"]))

        # Limit to top_k
        all_requirements = all_requirements[:matching_config.top_k_requirements]

        # Compute embeddings for requirements
        req_texts = [r[0] for r in all_requirements]
        req_embeddings = self.embedder.encode(
            req_texts,
            batch_size=self.config.embeddings.batch_size,
            normalize_embeddings=self.config.embeddings.normalize,
            convert_to_numpy=True,
        )

        # Compute embeddings for user skills
        user_skills = list(skill_lookup.keys())
        skill_embeddings = self.embedder.encode(
            user_skills,
            batch_size=self.config.embeddings.batch_size,
            normalize_embeddings=self.config.embeddings.normalize,
            convert_to_numpy=True,
        ) if user_skills else np.array([])

        # Match each requirement
        requirement_matches: list[RequirementMatch] = []

        for idx, (req_text, req_type, base_weight) in enumerate(all_requirements):
            req_embedding = req_embeddings[idx]

            best_match = self._find_best_match(
                req_text=req_text,
                req_embedding=req_embedding,
                user_skills=user_skills,
                skill_embeddings=skill_embeddings,
                skill_lookup=skill_lookup,
                req_type=req_type,
                base_weight=base_weight,
            )
            requirement_matches.append(best_match)

        # Compute overall score
        total_weight = sum(m.weighted_score for m in requirement_matches)
        max_possible = sum(
            weights["required_skill"] * multipliers["demonstrated"]
            for r in all_requirements if r[1] == "required"
        ) + sum(
            weights["preferred_skill"] * multipliers["demonstrated"]
            for r in all_requirements if r[1] == "preferred"
        )

        overall_score = total_weight / max_possible if max_possible > 0 else 0.0

        # Generate "why not" for low-ranked jobs
        why_not = None
        if overall_score < matching_config.low_rank_threshold:
            why_not = self._generate_why_not(requirement_matches, job)

        return MatchResult(
            job_id=job.id,
            score=round(overall_score, 4),
            per_requirement=requirement_matches,
            why_not=why_not,
            eligible=True,  # Set by eligibility check
        )

    def _find_best_match(
        self,
        req_text: str,
        req_embedding: np.ndarray,
        user_skills: list[str],
        skill_embeddings: np.ndarray,
        skill_lookup: dict[str, SkillEvidence],
        req_type: str,
        base_weight: float,
    ) -> RequirementMatch:
        """Find best matching user skill for a requirement."""
        matching_config = self.config.matching
        multipliers = matching_config.evidence_level_multipliers

        # Check exact match first
        req_normalized = normalize_skill(req_text)
        exact_match = req_normalized in user_skills

        best_skill = None
        best_similarity = 0.0

        if skill_embeddings.size > 0:
            # Compute similarities
            similarities = np.dot(skill_embeddings, req_embedding)
            best_idx = int(np.argmax(similarities))
            best_similarity = float(similarities[best_idx])
            best_skill = user_skills[best_idx]

        # Determine evidence level
        if best_skill and best_similarity >= matching_config.similarity_threshold:
            evidence = skill_lookup[best_skill]
            evidence_level = evidence.level.value
            freshness_weight = evidence.freshness_weight
        else:
            evidence_level = SkillLevel.MISSING.value
            freshness_weight = 0.0
            best_skill = None
            best_similarity = 0.0

        # Calculate weighted score
        level_multiplier = multipliers.get(evidence_level, 0.0)
        exact_bonus = matching_config.exact_match_bonus if exact_match else 0.0
        weighted_score = base_weight * level_multiplier * freshness_weight * (1 + exact_bonus)

        # Generate reason
        reason = self._generate_reason(
            req_text=req_text,
            matched_skill=best_skill,
            similarity=best_similarity,
            evidence_level=evidence_level,
            exact_match=exact_match,
            freshness_weight=freshness_weight,
        )

        return RequirementMatch(
            requirement=req_text,
            requirement_type=req_type,  # type: ignore
            matched_skill=best_skill,
            evidence_level=evidence_level,  # type: ignore
            similarity_score=round(best_similarity, 4),
            exact_match=exact_match,
            freshness_weight=round(freshness_weight, 4),
            weighted_score=round(weighted_score, 4),
            reason=reason,
        )

    def _generate_reason(
        self,
        req_text: str,
        matched_skill: str | None,
        similarity: float,
        evidence_level: str,
        exact_match: bool,
        freshness_weight: float,
    ) -> str:
        """Generate human-readable reason for match score."""
        parts = []

        if exact_match:
            parts.append(f"Exact match: '{req_text}'")
        elif matched_skill:
            parts.append(f"Matched to '{matched_skill}' (similarity: {similarity:.2f})")
        else:
            parts.append("No matching skill found")

        if evidence_level == "demonstrated":
            parts.append("demonstrated with evidence")
        elif evidence_level == "claimed":
            parts.append("claimed but not demonstrated")
        else:
            parts.append("missing from profile")

        if freshness_weight < 1.0:
            parts.append(f"freshness weight: {freshness_weight:.2f}")

        return "; ".join(parts)

    def _generate_why_not(self, matches: list[RequirementMatch], job: Job) -> str:
        """Generate explanation for low-ranked job."""
        missing_required = [m for m in matches if m.requirement_type == "required" and m.evidence_level == "missing"]
        missing_preferred = [m for m in matches if m.requirement_type == "preferred" and m.evidence_level == "missing"]
        claimed_only = [m for m in matches if m.evidence_level == "claimed"]

        reasons = []
        if missing_required:
            top_missing = ", ".join(m.requirement for m in missing_required[:3])
            reasons.append(f"Missing required skills: {top_missing}")
        if claimed_only:
            top_claimed = ", ".join(m.matched_skill or m.requirement for m in claimed_only[:3])
            reasons.append(f"Only claimed (not demonstrated): {top_claimed}")
        if missing_preferred:
            top_pref = ", ".join(m.requirement for m in missing_preferred[:3])
            reasons.append(f"Missing preferred skills: {top_pref}")

        if not reasons:
            reasons.append("Low overall match score")

        return ". ".join(reasons) + "."

    def rank_jobs(
        self,
        jobs: list[Job],
        skill_evidence: list[SkillEvidence],
    ) -> list[MatchResult]:
        """Rank multiple jobs by match score."""
        results = [self.match_job(job, skill_evidence) for job in jobs]
        results.sort(key=lambda r: r.score, reverse=True)
        return results


def match_job(
    job: Job,
    skill_evidence: list[SkillEvidence],
) -> MatchResult:
    """Convenience function for single job matching."""
    matcher = Matcher()
    return matcher.match_job(job, skill_evidence)


def rank_jobs(
    jobs: list[Job],
    skill_evidence: list[SkillEvidence],
) -> list[MatchResult]:
    """Convenience function for ranking multiple jobs."""
    matcher = Matcher()
    return matcher.rank_jobs(jobs, skill_evidence)