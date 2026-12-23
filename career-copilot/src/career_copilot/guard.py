"""
Truth Guard - 3-layer verification for every generated claim.

Layer 1 (Structure): Item cites at least one existing fact ID.
Layer 2 (Rules): Numbers, tools, leadership verbs, etc. must be in cited facts.
Layer 3 (Judge): Separate LLM call judges if item is supported by cited facts.

Returns: Accepted, Flagged for review, or Rejected.
"""

import re
from typing import Any
from .config import get_config
from .models import GuardResult, GuardLayer, GuardVerdict, Fact, LedgerEntry
from .llm_client import get_llm_client

_NUMBER = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?:%|[km]\b)?", re.IGNORECASE)
# A broader claim that a more specific tool in the facts supports.
_TOOL_ALIASES = {"sql": ("postgresql", "mysql")}


def _mentions(phrase: str, text: str) -> bool:
    """Whole-word match, so "led" is not found inside "handled"."""
    return re.search(rf"(?<!\w){re.escape(phrase)}(?!\w)", text, re.IGNORECASE) is not None


def _numbers(text: str) -> set[str]:
    """Numbers with their suffix, so "10" differs from "100" and "10k"."""
    return {n.lower() for n in _NUMBER.findall(re.sub(r"(?<=\d),(?=\d{3})", "", text))}


class TruthGuard:
    """Three-layer Truth Guard verification."""

    def __init__(self, profile_facts: list[Fact] | None = None):
        self.config = get_config()
        self.profile_facts = profile_facts or []
        self.fact_lookup = {f.id: f for f in self.profile_facts}
        self._judge_client = None

    def verify(
        self,
        item_text: str,
        fact_ids: list[str],
        item_type: str = "bullet",
    ) -> GuardResult:
        """
        Run all three layers of Truth Guard.

        Args:
            item_text: The text to verify (bullet, cover letter para, form answer).
            fact_ids: Fact IDs cited by the item.
            item_type: Type of item for context.

        Returns:
            GuardResult with per-layer verdicts and final status.
        """
        model_info = get_llm_client().get_model_info()

        # Layer 1: Structure
        structure_verdict = self._check_structure(fact_ids)

        # Layer 2: Rules
        rules_verdict, unsupported_phrase = self._check_rules(item_text, fact_ids)

        # Layer 3: Judge (if enabled and previous layers passed)
        judge_verdict = GuardVerdict.PASSED
        judge_reasoning = None
        if self.config.truth_guard.judge.enabled and structure_verdict == GuardVerdict.PASSED:
            judge_verdict, judge_reasoning, unsupported_phrase = self._judge_item(
                item_text, fact_ids, unsupported_phrase
            )

        # Combine verdicts
        layer_results = {
            GuardLayer.STRUCTURE: structure_verdict,
            GuardLayer.RULES: rules_verdict,
            GuardLayer.JUDGE: judge_verdict,
        }

        final_status, failed_layer = self._combine_verdicts(layer_results)

        return GuardResult(
            item_text=item_text,
            item_type=item_type,  # type: ignore
            fact_ids=fact_ids,
            layer_results=layer_results,
            failed_layer=failed_layer,
            unsupported_phrase=unsupported_phrase,
            judge_reasoning=judge_reasoning,
            final_status=final_status,
            model_name=model_info["model"],
            model_version=model_info["model_version"],
        )

    def _check_structure(self, fact_ids: list[str]) -> GuardVerdict:
        """Layer 1: Item must cite at least one existing fact ID."""
        if not fact_ids:
            return GuardVerdict.FAILED

        # Check all cited fact IDs exist in profile
        for fid in fact_ids:
            if fid not in self.fact_lookup:
                return GuardVerdict.FAILED

        return GuardVerdict.PASSED

    def _check_rules(self, item_text: str, fact_ids: list[str]) -> tuple[GuardVerdict, str | None]:
        """Layer 2: Check numbers, tools, leadership verbs, etc. against cited facts."""
        rules_config = self.config.truth_guard.rules
        cited_facts_text = " ".join(self.fact_lookup[fid].text for fid in fact_ids if fid in self.fact_lookup)

        # Check numbers and percentages
        if rules_config.check_numbers or rules_config.check_percentages:
            unsupported = _numbers(item_text) - _numbers(cited_facts_text)
            if not rules_config.check_numbers:
                unsupported = {n for n in unsupported if n.endswith("%")}
            if unsupported:
                num = sorted(unsupported)[0]
                return GuardVerdict.FAILED, f"Number '{num}' not in cited facts"

        # Check tool names (from a known list)
        if rules_config.check_tool_names:
            tools_in_item = self._extract_tools(item_text)
            for tool in tools_in_item:
                names = (tool, *_TOOL_ALIASES.get(tool, ()))
                if not any(_mentions(name, cited_facts_text) for name in names):
                    return GuardVerdict.FAILED, f"Tool '{tool}' not in cited facts"

        # Check team size
        if rules_config.check_team_size:
            team_patterns = [
                r'\bteam of \d+\b',
                r'\b\d+ person team\b',
                r'\b\d+ people\b',
                r'\b\d+ members\b',
            ]
            for pattern in team_patterns:
                matches = re.findall(pattern, item_text, re.IGNORECASE)
                for match in matches:
                    if not _mentions(match, cited_facts_text):
                        return GuardVerdict.FAILED, f"Team size claim '{match}' not in cited facts"

        # Check durations
        if rules_config.check_durations:
            duration_patterns = [
                r'\b\d+ months?\b',
                r'\b\d+ years?\b',
                r'\b\d+ weeks?\b',
                r'\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* \d{4}\b',
            ]
            for pattern in duration_patterns:
                matches = re.findall(pattern, item_text, re.IGNORECASE)
                for match in matches:
                    if not _mentions(match, cited_facts_text):
                        return GuardVerdict.FAILED, f"Duration '{match}' not in cited facts"

        # Check leadership verbs
        if rules_config.check_leadership_verbs:
            for verb in rules_config.leadership_verbs:
                if re.search(rf'\b{verb}\b', item_text, re.IGNORECASE):
                    if not _mentions(verb, cited_facts_text):
                        return GuardVerdict.FAILED, f"Leadership verb '{verb}' not in cited facts"

        # Check deployment claims
        if rules_config.check_deployment_claims:
            deploy_keywords = ["deployed", "launched", "released", "shipped", "in production", "live"]
            for kw in deploy_keywords:
                if re.search(rf'\b{kw}\b', item_text, re.IGNORECASE):
                    if not _mentions(kw, cited_facts_text):
                        return GuardVerdict.FAILED, f"Deployment claim '{kw}' not in cited facts"

        # Check measured results
        if rules_config.check_measured_results:
            result_keywords = ["improved", "increased", "reduced", "optimized", "achieved", "resulted in"]
            for kw in result_keywords:
                if re.search(rf'\b{kw}\b', item_text, re.IGNORECASE):
                    # Check if there's a number nearby
                    if re.search(rf'{kw}.*\d+|\d+.*{kw}', item_text, re.IGNORECASE):
                        if not _mentions(kw, cited_facts_text):
                            return GuardVerdict.FAILED, f"Measured result claim '{kw}' not in cited facts"

        return GuardVerdict.PASSED, None

    def _extract_tools(self, text: str) -> list[str]:
        """Extract known tool names from text."""
        # Common tools - in practice, this would be a comprehensive list
        known_tools = [
            "python", "pytorch", "tensorflow", "keras", "sklearn", "scikit-learn",
            "pandas", "numpy", "matplotlib", "seaborn", "opencv", "cv2",
            "docker", "kubernetes", "k8s", "aws", "gcp", "azure",
            "git", "github", "gitlab", "ci/cd", "jenkins", "github actions",
            "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
            "kafka", "rabbitmq", "grpc", "rest", "graphql",
            "react", "node", "typescript", "java", "spring", "go", "rust",
            "linux", "bash", "sql", "mlflow", "kubeflow", "wandb",
            "huggingface", "transformers", "llama", "gpt", "bert",
            "lora", "qlora", "rag", "langchain", "llamaindex",
        ]
        found = []
        text_lower = text.lower()
        for tool in known_tools:
            if re.search(rf'\b{re.escape(tool)}\b', text_lower):
                found.append(tool)
        return found

    def _judge_item(
        self,
        item_text: str,
        fact_ids: list[str],
        existing_unsupported: str | None,
    ) -> tuple[GuardVerdict, str, str | None]:
        """Layer 3: LLM judge verdict."""
        client = get_llm_client()
        judge_config = self.config.truth_guard.judge

        # Build cited facts text
        cited_facts = []
        for fid in fact_ids:
            if fid in self.fact_lookup:
                fact = self.fact_lookup[fid]
                cited_facts.append(f"- {fid}: {fact.text}")

        facts_text = "\n".join(cited_facts) if cited_facts else "No cited facts found."

        prompt = f"""You are a strict fact-checker. Judge if the ITEM is fully supported by the CITED FACTS.

CITED FACTS:
{facts_text}

ITEM TO VERIFY:
{item_text}

VERDICT OPTIONS:
- "supported": Every claim in the item is directly stated in or directly derivable from the cited facts.
- "partly_supported": Some claims are supported, others are not. Quote the unsupported phrase.
- "unsupported": The item makes claims not in the cited facts. Quote the unsupported phrase.

Respond with JSON:
{{
  "verdict": "supported|partly_supported|unsupported",
  "reasoning": "Brief explanation",
  "unsupported_phrase": "Exact phrase not supported (or null)"
}}"""

        messages = [
            {"role": "system", "content": "You are a strict fact-checker. Output JSON only."},
            {"role": "user", "content": prompt},
        ]

        # Use main LLM model if judge model not specified
        judge_model = judge_config.model if judge_config.model else self.config.llm.model
        
        try:
            response = client.chat_completion(
                messages=messages,
                model=judge_model,
                temperature=judge_config.temperature,
                max_tokens=judge_config.max_tokens,
                response_format={"type": "json_object"} if self.config.llm.provider not in ("ollama", "groq") else None,
            )

            import json
            result = json.loads(response.choices[0].message.content)

            verdict_map = {
                "supported": GuardVerdict.PASSED,
                "partly_supported": GuardVerdict.FLAGGED,
                "unsupported": GuardVerdict.FAILED,
            }
            verdict = verdict_map.get(result.get("verdict", "unsupported"), GuardVerdict.FAILED)
            reasoning = result.get("reasoning", "")
            unsupported = result.get("unsupported_phrase")

            # Prefer existing unsupported phrase from rules layer
            if existing_unsupported:
                unsupported = existing_unsupported

            return verdict, reasoning, unsupported

        except Exception as e:
            # On judge failure, default to flagged for manual review
            return GuardVerdict.FLAGGED, f"Judge error: {e}", existing_unsupported

    def _combine_verdicts(
        self,
        layer_results: dict[GuardLayer, GuardVerdict],
    ) -> tuple[str, GuardLayer | None]:
        """Combine layer verdicts into final status."""
        # If any layer FAILED -> Rejected
        for layer, verdict in layer_results.items():
            if verdict == GuardVerdict.FAILED:
                return "rejected", layer

        # If any layer FLAGGED -> Flagged
        for layer, verdict in layer_results.items():
            if verdict == GuardVerdict.FLAGGED:
                return "flagged", layer

        # All PASSED -> Accepted
        return "accepted", None

    def create_ledger_entry(
        self,
        guard_result: GuardResult,
        profile_hash: str,
        job_id: str | None = None,
        portal: str | None = None,
    ) -> LedgerEntry:
        """Create a claim ledger entry from guard result."""
        import uuid
        from datetime import datetime

        entry_id = f"le_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"

        layer_verdicts = {
            layer.value: verdict.value
            for layer, verdict in guard_result.layer_results.items()
        }

        return LedgerEntry(
            id=entry_id,
            item_text=guard_result.item_text,
            item_type=guard_result.item_type,
            fact_ids=guard_result.fact_ids,
            layer_verdicts=layer_verdicts,
            final_status=guard_result.final_status,
            model_name=guard_result.model_name or "unknown",
            model_version=guard_result.model_version or "unknown",
            profile_hash=profile_hash,
            created_at=datetime.utcnow(),
            job_id=job_id,
            portal=portal,
        )


def verify_item(
    item_text: str,
    fact_ids: list[str],
    profile_facts: list[Fact],
    item_type: str = "bullet",
) -> GuardResult:
    """Convenience function for single item verification."""
    guard = TruthGuard(profile_facts)
    return guard.verify(item_text, fact_ids, item_type)