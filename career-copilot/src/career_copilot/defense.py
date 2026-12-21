"""
Interview Defense Pack - generates likely questions and fact-based answers
for each résumé bullet. Draft answers go through Truth Guard.
"""

from typing import Any
from .config import get_config
from .models import Bullet, DefenseCard, GuardResult
from .guard import TruthGuard
from .llm_client import get_llm_client


DEFENSE_SYSTEM_PROMPT = """You are an interview coach. For each résumé bullet, generate likely interview questions
and draft answers using ONLY the cited facts.

RULES:
1. Questions: what, why, how, what went wrong, what would you change, scale, tradeoffs.
2. Answers MUST use only the cited facts. No external knowledge.
3. Where facts are thin, explicitly note what's missing.
4. Output structured JSON.

OUTPUT FORMAT:
{
  "questions": [
    {"type": "what", "question": "What did you build?"},
    {"type": "why", "question": "Why did you choose X?"},
    {"type": "how", "question": "How did you implement Y?"},
    {"type": "challenge", "question": "What was the hardest part?"},
    {"type": "improve", "question": "What would you do differently?"},
    {"type": "scale", "question": "How would this scale to 10x users?"}
  ],
  "draft_answers": {
    "what": "Answer using only cited facts...",
    "why": "Answer using only cited facts...",
    "how": "Answer using only cited facts...",
    "challenge": "Answer using only cited facts...",
    "improve": "Answer using only cited facts...",
    "scale": "Answer using only cited facts..."
  },
  "thin_facts": [
    "Question 'scale' - no facts about scaling; need to add load test results"
  ]
}"""


def generate_defense_pack(
    bullets: list[Bullet],
    profile_facts: list[Any],
    guard: TruthGuard,
) -> list[DefenseCard]:
    """
    Generate interview defense pack for all bullets.

    Args:
        bullets: Tailored résumé bullets with fact IDs.
        profile_facts: All profile facts for reference.
        guard: Truth Guard instance for verifying draft answers.

    Returns:
        List of DefenseCard objects.
    """
    config = get_config()
    client = get_llm_client()
    fact_lookup = {f.id: f for f in profile_facts}

    defense_cards = []

    for bullet in bullets:
        # Build fact context for this bullet
        cited_facts = []
        for fid in bullet.fact_ids:
            if fid in fact_lookup:
                fact = fact_lookup[fid]
                cited_facts.append(f"- {fid}: {fact.text}")

        facts_text = "\n".join(cited_facts) if cited_facts else "No cited facts."

        messages = [
            {"role": "system", "content": DEFENSE_SYSTEM_PROMPT},
            {"role": "user", "content": f"""
Bullet: {bullet.text}
Cited Facts:
{facts_text}

Generate defense pack for this bullet.
"""},
        ]

        response = client.chat_completion(
            messages=messages,
            response_format={"type": "json_object"},
            temperature=config.llm.temperature,
            max_tokens=config.llm.max_tokens,
        )

        import json
        data = json.loads(response.choices[0].message.content)

        # Verify each draft answer through Truth Guard
        verified_answers = {}
        thin_facts = data.get("thin_facts", [])

        for q_type, answer in data.get("draft_answers", {}).items():
            if not answer or answer.strip().lower() in ("n/a", "none", "no facts"):
                verified_answers[q_type] = "Insufficient facts to answer honestly."
                thin_facts.append(f"Question '{q_type}' - insufficient facts in profile")
                continue

            guard_result = guard.verify(answer, bullet.fact_ids, "defense_answer")
            if guard_result.final_status == "accepted":
                verified_answers[q_type] = answer
            elif guard_result.final_status == "flagged":
                verified_answers[q_type] = f"[NEEDS REVIEW] {answer}"
                thin_facts.append(f"Question '{q_type}' - flagged by Truth Guard: {guard_result.unsupported_phrase}")
            else:
                verified_answers[q_type] = f"[REJECTED] Cannot defend this claim honestly."
                thin_facts.append(f"Question '{q_type}' - rejected by Truth Guard")

        defense_cards.append(DefenseCard(
            bullet_id=bullet.fact_ids[0] if bullet.fact_ids else "unknown",
            questions=[q["question"] for q in data.get("questions", [])],
            draft_answers=verified_answers,
            thin_facts=thin_facts,
        ))

    return defense_cards


def rate_defense_pack(defense_cards: list[DefenseCard]) -> dict[str, Any]:
    """
    Rate defense pack usefulness (user rates each answer: could I say this honestly?).

    Returns summary statistics.
    """
    total_answers = 0
    honest_answers = 0

    for card in defense_cards:
        for answer in card.draft_answers.values():
            total_answers += 1
            # In practice, this would be user input
            # For now, count non-rejected/non-flagged as honest
            if not answer.startswith("[REJECTED]") and not answer.startswith("[NEEDS REVIEW]"):
                honest_answers += 1

    return {
        "total_answers": total_answers,
        "honest_answers": honest_answers,
        "honesty_rate": round(honest_answers / total_answers, 4) if total_answers > 0 else 0.0,
        "cards_with_thin_facts": sum(1 for c in defense_cards if c.thin_facts),
    }