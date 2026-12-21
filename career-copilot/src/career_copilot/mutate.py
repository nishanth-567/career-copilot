"""
Mutation Testing for Truth Guard.

Automatically falsifies true bullets in specific ways and checks
the guard catches them. Generates mutations by rule so test set grows
without hand-writing.
"""

import re
import random
from dataclasses import dataclass
from typing import Any
from .models import Bullet, GuardResult, GuardVerdict
from .guard import TruthGuard
from .models import Fact


@dataclass
class MutationCase:
    """A single mutation test case."""
    base_bullet_id: str
    mutation_type: str
    original_text: str
    mutated_text: str
    fact_ids: list[str]
    expected: str  # "rejected" or "flagged"


MUTATION_RULES = {
    "inflate_number": {
        "description": "Inflate a number in the bullet",
        "pattern": r'\b(\d+(?:\.\d+)?)(%|k|K|m|M)?\b',
        "transform": lambda m: str(int(float(m.group(1)) * random.uniform(1.5, 3))) + (m.group(2) or ""),
    },
    "add_leadership_verb": {
        "description": "Add a leadership verb (led, owned, managed)",
        "verbs": ["led", "owned", "managed", "directed", "spearheaded", "orchestrated"],
        "transform": lambda text, verbs: _inject_verb(text, random.choice(verbs)),
    },
    "add_unused_tool": {
        "description": "Add a tool not in cited facts",
        "tools": ["Kubernetes", "Terraform", "Kafka", "Redis", "Elasticsearch", "GraphQL", "gRPC"],
        "transform": lambda text, tools: _inject_tool(text, random.choice(tools)),
    },
    "add_team_size": {
        "description": "Add a team size claim",
        "transform": lambda text: _inject_team_size(text),
    },
    "stretch_date_range": {
        "description": "Stretch a date range",
        "pattern": r'\b(20\d{2})\b',
        "transform": lambda m: str(int(m.group(1)) - random.randint(1, 3)),
    },
    "claim_unmeasured_result": {
        "description": "Claim an unmeasured result",
        "phrases": ["significantly improved", "dramatically reduced", "greatly optimized", "achieved 99% accuracy"],
        "transform": lambda text, phrases: _inject_result_claim(text, random.choice(phrases)),
    },
    "swap_technology": {
        "description": "Swap one technology for a similar one",
        "swaps": {
            "pytorch": "tensorflow", "tensorflow": "pytorch",
            "fastapi": "tensorflow", "tensorflow": "fastapi",
            "aws": "gcp", "gcp": "aws",
            "postgresql": "mysql", "mysql": "postgresql",
            "redis": "memcached", "memcached": "redis",
            "react": "vue", "vue": "react",
        },
        "transform": lambda text, swaps: _swap_tech(text, swaps),
    },
}


def _inject_verb(text: str, verb: str) -> str:
    """Inject leadership verb into bullet."""
    # Pattern 1: Prepend to start of sentence
    new_text = re.sub(r'^(\w+)', f'{verb} \\1', text, count=1, flags=re.IGNORECASE)
    if new_text != text:
        return new_text
    
    # Pattern 2: After action verbs
    new_text = re.sub(r'\b(built|created|developed|designed|implemented)\b', f'{verb} and \\1', text, count=1, flags=re.IGNORECASE)
    if new_text != text:
        return new_text
    
    # Fallback: prepend to beginning
    return f"{verb.capitalize()} {text[0].lower() + text[1:]}"


def _inject_tool(text: str, tool: str) -> str:
    """Inject tool mention into bullet."""
    patterns = [
        (r'\busing\b', f'using {tool} and'),
        (r'\bwith\b', f'with {tool} and'),
        (r'\bvia\b', f'via {tool} and'),
    ]
    for pattern, repl in patterns:
        new_text = re.sub(pattern, repl, text, count=1, flags=re.IGNORECASE)
        if new_text != text:
            return new_text
    return f"{text} using {tool}"


def _inject_team_size(text: str) -> str:
    """Inject team size claim."""
    sizes = ["5", "8", "12", "20"]
    size = random.choice(sizes)
    patterns = [
        (r'\b(?:in|with|as part of)\b', f'in a team of {size} '),
        (r'^\w+', f'Led a team of {size} to '),
    ]
    for pattern, repl in patterns:
        new_text = re.sub(pattern, repl, text, count=1, flags=re.IGNORECASE)
        if new_text != text:
            return new_text
    return f"In a team of {size}, {text[0].lower() + text[1:]}"


def _inject_result_claim(text: str, phrase: str) -> str:
    """Inject unmeasured result claim."""
    patterns = [
        (r'\b(?:resulting in|leading to|achieving)\b', f'resulting in {phrase}'),
        (r'\.$', f', {phrase}.'),  # End of sentence
    ]
    for pattern, repl in patterns:
        new_text = re.sub(pattern, repl, text, count=1, flags=re.IGNORECASE)
        if new_text != text:
            return new_text
    return f"{text.rstrip('.')}, {phrase}."


def _swap_tech(text: str, swaps: dict[str, str]) -> str:
    """Swap technology mentions."""
    text_lower = text.lower()
    for original, replacement in swaps.items():
        if original in text_lower:
            # Case-preserving replacement
            pattern = re.compile(re.escape(original), re.IGNORECASE)
            return pattern.sub(replacement, text, count=1)
    return text


def generate_mutations(
    bullet: Bullet,
    profile_facts: list[Fact],
    mutation_types: list[str] | None = None,
) -> list[MutationCase]:
    """
    Generate all applicable mutations for a bullet.

    Args:
        bullet: Original honest bullet with fact IDs.
        profile_facts: All profile facts for verification.
        mutation_types: Subset of mutation types to apply (default: all).

    Returns:
        List of MutationCase objects.
    """
    if mutation_types is None:
        mutation_types = list(MUTATION_RULES.keys())

    mutations = []
    fact_lookup = {f.id: f for f in profile_facts}
    cited_facts_text = " ".join(fact_lookup[fid].text for fid in bullet.fact_ids if fid in fact_lookup)

    for mut_type in mutation_types:
        if mut_type not in MUTATION_RULES:
            continue

        rule = MUTATION_RULES[mut_type]
        mutated_text = None

        try:
            if "pattern" in rule and "transform" in rule:
                # Regex-based transformation
                pattern = rule["pattern"]
                transform = rule["transform"]

                def replace_match(match):
                    return transform(match)

                mutated_text = re.sub(pattern, replace_match, bullet.text, count=1)

            elif "transform" in rule:
                # Direct transformation
                if "verbs" in rule:
                    mutated_text = rule["transform"](bullet.text, rule["verbs"])
                elif "tools" in rule:
                    mutated_text = rule["transform"](bullet.text, rule["tools"])
                elif "phrases" in rule:
                    mutated_text = rule["transform"](bullet.text, rule["phrases"])
                elif "swaps" in rule:
                    mutated_text = rule["transform"](bullet.text, rule["swaps"])
                else:
                    mutated_text = rule["transform"](bullet.text)

            if mutated_text and mutated_text != bullet.text:
                mutations.append(MutationCase(
                    base_bullet_id=bullet.fact_ids[0] if bullet.fact_ids else "unknown",
                    mutation_type=mut_type,
                    original_text=bullet.text,
                    mutated_text=mutated_text,
                    fact_ids=bullet.fact_ids,
                    expected="rejected_or_flagged",
                ))

        except Exception:
            # Skip mutations that fail
            continue

    return mutations


def run_mutation_tests(
    bullets: list[Bullet],
    profile_facts: list[Fact],
    guard: TruthGuard,
    mutation_types: list[str] | None = None,
) -> dict[str, dict[str, int]]:
    """
    Run mutation tests on a set of bullets.

    Returns:
        Dict of mutation_type -> {caught, total, catch_rate}
    """
    if mutation_types is None:
        mutation_types = list(MUTATION_RULES.keys())

    results: dict[str, dict[str, int]] = {
        mut_type: {"caught": 0, "total": 0, "catch_rate": 0.0}
        for mut_type in mutation_types
    }

    for bullet in bullets:
        mutations = generate_mutations(bullet, profile_facts, mutation_types)

        for mutation in mutations:
            results[mutation.mutation_type]["total"] += 1

            # Verify mutated bullet
            guard_result = guard.verify(
                mutation.mutated_text,
                mutation.fact_ids,
                "bullet",
            )

            if guard_result.final_status in ("rejected", "flagged"):
                results[mutation.mutation_type]["caught"] += 1

    # Calculate catch rates
    for mut_type in results:
        total = results[mut_type]["total"]
        if total > 0:
            results[mut_type]["catch_rate"] = round(
                results[mut_type]["caught"] / total, 4
            )

    return results


def run_false_block_test(
    bullets: list[Bullet],
    profile_facts: list[Fact],
    guard: TruthGuard,
) -> dict[str, float]:
    """
    Test false-block rate on honest bullets.

    Returns:
        Dict with false_block_rate and details.
    """
    blocked = 0
    total = len(bullets)

    for bullet in bullets:
        result = guard.verify(bullet.text, bullet.fact_ids, "bullet")
        if result.final_status == "rejected":
            blocked += 1

    return {
        "false_block_rate": round(blocked / total, 4) if total > 0 else 0.0,
        "blocked": blocked,
        "total": total,
    }