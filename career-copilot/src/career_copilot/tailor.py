"""
Résumé and cover letter tailoring.

Generates tailored bullets and cover letters using ONLY matched facts.
Every bullet cites fact IDs for Truth Guard verification.
"""

import json
import re
from typing import Any
from .config import get_config
from .models import Job, MatchResult, SkillEvidence, Bullet, CoverLetter, TailoredResume
from .llm_client import get_llm_client
from .jobs import JobParseError


TAILOR_SYSTEM_PROMPT = """You are a precise résumé tailor. Write bullets and cover letters using ONLY the provided facts.

RULES:
1. Every bullet MUST cite fact IDs from the provided facts. Format: "Fact IDs: [fact.id.1, fact.id.2]"
2. Do NOT invent, inflate, or assume anything not in the facts.
3. Use exact numbers, tool names, durations from the facts.
4. No leadership verbs (led, owned, managed) unless explicitly in facts.
5. No deployment/result claims unless measured in facts.
6. Output structured JSON only.
7. If you cannot write a bullet for a requirement, omit it - do not guess.

OUTPUT FORMAT:
{
  "professional_summary": "2-3 sentence summary using only facts",
  "bullets": [
    {"text": "Bullet text", "fact_ids": ["fact.id.1"], "requirement_matched": "requirement text"}
  ],
  "skills_section": ["skill1", "skill2"],
  "cover_letter": {
    "paragraphs": ["para1", "para2"],
    "fact_ids": ["fact.id.1", "fact.id.2"]
  }
}"""


def _extract_first_json_object(text: str) -> str:
    """Extract the first complete JSON object from text by balancing braces."""
    start = text.find('{')
    if start == -1:
        return text

    brace_count = 0
    in_string = False
    escape_next = False

    for i in range(start, len(text)):
        char = text[i]

        if escape_next:
            escape_next = False
            continue

        if char == '\\':
            escape_next = True
            continue

        if char == '"' and not escape_next:
            in_string = not in_string
            continue

        if not in_string:
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
                if brace_count == 0:
                    return text[start:i+1]

    # If we didn't find balanced braces, return from first { to end
    return text[start:]


def _build_fact_context(skill_evidence: list[SkillEvidence], profile_facts: list[Any]) -> str:
    """Build fact context for LLM prompt."""
    lines = []

    # Group facts by skill
    for se in skill_evidence:
        if se.level.value == "missing":
            continue
        lines.append(f"\nSkill: {se.skill} ({se.level.value})")
        lines.append(f"  Freshness weight: {se.freshness_weight:.2f}")
        lines.append(f"  Supporting facts: {', '.join(se.fact_ids) if se.fact_ids else 'GitHub signals'}")

        # Include fact texts
        for fact_id in se.fact_ids:
            fact = next((f for f in profile_facts if f.id == fact_id), None)
            if fact:
                lines.append(f"    - {fact.id}: {fact.text}")

    return "\n".join(lines)


def _build_requirement_context(match_result: MatchResult) -> str:
    """Build requirement context for LLM prompt."""
    lines = []
    for rm in match_result.per_requirement:
        status = "✓" if rm.evidence_level == "demonstrated" else ("~" if rm.evidence_level == "claimed" else "✗")
        lines.append(f"  {status} [{rm.requirement_type}] {rm.requirement}")
        if rm.matched_skill:
            lines.append(f"      → matched: {rm.matched_skill} (sim: {rm.similarity_score:.2f})")
    return "\n".join(lines)


def _infer_evidence_level(fact_ids: list[str], skill_evidence: list[SkillEvidence]) -> str:
    """Infer evidence level from fact IDs."""
    for se in skill_evidence:
        if any(fid in se.fact_ids for fid in fact_ids):
            return se.level.value
    return "demonstrated"


def tailor_resume(
    job: Job,
    match_result: MatchResult,
    skill_evidence: list[SkillEvidence],
    profile_facts: list[Any],  # List of Fact models
) -> TailoredResume:
    """
    Generate tailored résumé for a job.

    Args:
        job: Parsed job description.
        match_result: Matching result with requirement matches.
        skill_evidence: Skill evidence with fact IDs.
        profile_facts: All profile facts for reference.

    Returns:
        TailoredResume with bullets citing fact IDs.
    """
    config = get_config()
    client = get_llm_client()

    # Build fact context for LLM
    fact_context = _build_fact_context(skill_evidence, profile_facts)
    req_context = _build_requirement_context(match_result)

    messages = [
        {"role": "system", "content": TAILOR_SYSTEM_PROMPT},
        {"role": "user", "content": f"""
Job: {job.title} at {job.company}
Requirements:
{req_context}

Available Facts:
{fact_context}

Generate tailored résumé and cover letter.
"""},
    ]

    response = client.chat_completion(
        messages=messages,
        response_format={"type": "json_object"} if config.llm.provider not in ("ollama", "groq") else None,
        temperature=config.llm.temperature,
        max_tokens=config.llm.max_tokens,
    )

    content = response.choices[0].message.content
    if not content:
        raise JobParseError("Empty response from LLM")

    # Extract JSON from response (handle markdown code fences and extra text)
    content = content.strip()

    # Try to extract JSON from markdown code fences
    json_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', content, re.DOTALL)
    if json_match:
        content = json_match.group(1)
    else:
        # Try to find the first complete JSON object in the content
        content = _extract_first_json_object(content)

    content = content.strip()

    data = json.loads(content)

    # Parse bullets
    bullets = []
    for b in data.get("bullets", []):
        bullets.append(Bullet(
            text=b["text"],
            fact_ids=b["fact_ids"],
            requirement_matched=b.get("requirement_matched"),
            evidence_level=_infer_evidence_level(b["fact_ids"], skill_evidence),
        ))

    # Parse cover letter
    cover_letter = None
    if data.get("cover_letter"):
        cl_data = data["cover_letter"]
        cover_letter = CoverLetter(
            paragraphs=cl_data["paragraphs"],
            fact_ids=cl_data["fact_ids"],
            job_id=job.id,
        )

    return TailoredResume(
        job_id=job.id,
        professional_summary=data.get("professional_summary"),
        bullets=bullets,
        skills_section=data.get("skills_section", []),
    )


def generate_cover_letter(
    job: Job,
    match_result: MatchResult,
    skill_evidence: list[SkillEvidence],
    profile_facts: list[Any],
) -> CoverLetter:
    """Generate standalone cover letter."""
    # This could be a separate LLM call or extracted from tailor_resume
    # For now, reuse the tailoring logic
    resume = tailor_resume(job, match_result, skill_evidence, profile_facts)
    # Would need separate cover letter generation
    raise NotImplementedError("Standalone cover letter generation - implement in Phase 2")