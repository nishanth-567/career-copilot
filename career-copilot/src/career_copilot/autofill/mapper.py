"""
Field Mapper - maps form labels to profile values using exact rules + embeddings.
"""

import re
from typing import Any

import numpy as np
from sentence_transformers import SentenceTransformer

from ..config import get_config
from .adapters.base import FormField

_MANUAL_REVIEW_FIELD = re.compile(
    r"\b(?:"
    r"attest(?:ation)?|certif(?:y|ication)|consent|declare|i agree|"
    r"captcha|g-recaptcha-response|h-captcha-response|cf-turnstile-response|human verification|work authorization|authorized to work|"
    r"visa status|citizenship|nationality|sponsorship|salary|compensation|"
    r"gender|race|ethnicity|caste|religion|disability|veteran|pronouns|"
    r"date of birth|birth date|social security|ssn|"
    # Another person's details, or a name part the profile does not hold.
    r"emergency|referr(?:al|er|ed)|references?|referee|recruiter|manager|parent|guardian|"
    r"middle name"
    r")\b",
    re.IGNORECASE,
)


class FieldMapper:
    """Maps form fields to profile values with confidence scoring."""

    def __init__(self):
        self.config = get_config()
        self._embedder: SentenceTransformer | None = None

        # Exact match rules: form label keywords -> profile keys
        self.exact_rules = {
            # Personal info
            "full name": "full_name",
            "first name": "first_name",
            "last name": "last_name",
            "email": "email",
            "phone": "phone",
            "mobile": "phone",
            "address": "address",
            "city": "city",
            "state": "state",
            "country": "country",
            "zip": "zip_code",
            "postal code": "zip_code",
            "linkedin": "linkedin_url",
            "github": "github_url",
            "portfolio": "portfolio_url",
            "website": "portfolio_url",
            # Education
            "university": "university",
            "college": "university",
            "institute": "university",
            "degree": "degree",
            "major": "degree_branch",
            "specialization": "degree_branch",
            "graduation year": "graduation_year",
            "graduation date": "graduation_year",
            "cgpa": "cgpa",
            "gpa": "cgpa",
            # Work auth
            "work authorization": "work_authorization",
            "visa status": "visa_status",
            "citizenship": "citizenship",
            "require sponsorship": "requires_sponsorship",
            # Availability
            "notice period": "notice_period_days",
            "availability": "availability_date",
            "start date": "availability_date",
            "earliest start": "availability_date",
        }

    @property
    def embedder(self) -> SentenceTransformer:
        if self._embedder is None:
            self._embedder = SentenceTransformer(
                self.config.embeddings.model,
                device=self.config.embeddings.device,
            )
        return self._embedder

    def map_fields(
        self,
        form_fields: list[FormField],
        profile_data: dict[str, Any],
    ) -> dict[str, dict[str, Any]]:
        """
        Map form fields to profile values.

        Returns: field_name -> {value, confidence, source, fact_ids}
        """
        mappings = {}

        # Prepare profile embeddings for semantic matching
        profile_keys = list(profile_data.keys())
        profile_embeddings = self.embedder.encode(
            profile_keys,
            normalize_embeddings=True,
        ) if profile_keys else np.array([])

        for field in form_fields:
            mapping = self._map_single_field(field, profile_data, profile_keys, profile_embeddings)
            mappings[field.name] = mapping

        return mappings

    def _map_single_field(
        self,
        field: FormField,
        profile_data: dict[str, Any],
        profile_keys: list[str],
        profile_embeddings: np.ndarray,
    ) -> dict[str, Any]:
        """Map a single form field."""
        label = (field.label or field.name or "").lower()
        identifying_text = f"{label} {field.name}".lower()

        if _MANUAL_REVIEW_FIELD.search(identifying_text):
            return {
                "value": None,
                "confidence": 0.0,
                "source": "manual_review",
                "profile_key": None,
                "fact_ids": [],
                "reason": "This field requires your explicit review and answer",
            }

        if field.field_type.lower() in {"checkbox", "radio", "file", "password", "button", "submit"}:
            return {
                "value": None,
                "confidence": 0.0,
                "source": "manual_review",
                "profile_key": None,
                "fact_ids": [],
                "reason": f"Field type '{field.field_type}' is not autofilled",
            }

        def exact_value(value: Any) -> Any | None:
            if field.field_type.lower() != "select" or not field.options:
                return value
            return next(
                (option for option in field.options if str(option).strip().lower() == str(value).strip().lower()),
                None,
            )

        # A field labelled only "Name" asks for the full name.
        if re.sub(r"[^a-z]", "", label) == "name" and profile_data.get("full_name"):
            return {
                "value": profile_data["full_name"],
                "confidence": self.config.autofill.mapper.exact_match_threshold,
                "source": "exact_rule",
                "profile_key": "full_name",
                "fact_ids": [],
            }

        # 1. Try exact rules
        for rule_key, profile_key in self.exact_rules.items():
            if rule_key in label:
                if profile_key in profile_data and profile_data[profile_key]:
                    value = exact_value(profile_data[profile_key])
                    if value is None:
                        break
                    return {
                        "value": value,
                        "confidence": self.config.autofill.mapper.exact_match_threshold,
                        "source": "exact_rule",
                        "profile_key": profile_key,
                        "fact_ids": [],
                    }

        # 2. Try semantic similarity
        best_score = 0.0
        best_idx: int | None = None
        if profile_embeddings.size > 0 and field.field_type.lower() != "select":
            field_embedding = self.embedder.encode(
                [label],
                normalize_embeddings=True,
            )[0]

            similarities = np.dot(profile_embeddings, field_embedding)
            best_idx = int(np.argmax(similarities))
            best_score = float(similarities[best_idx])

            if best_score >= self.config.autofill.mapper.embedding_threshold:
                profile_key = profile_keys[best_idx]
                if profile_data.get(profile_key):
                    return {
                        "value": profile_data[profile_key],
                        "confidence": best_score,
                        "source": "embedding",
                        "profile_key": profile_key,
                        "fact_ids": [],
                    }

        # 3. Low confidence - ask user
        if best_idx is not None and best_score >= self.config.autofill.mapper.ask_user_below:
            return {
                "value": None,
                "confidence": best_score,
                "source": "needs_review",
                "profile_key": profile_keys[best_idx] if profile_keys else None,
                "fact_ids": [],
                "reason": f"Low confidence ({best_score:.2f}) for field '{field.label}'",
            }

        # 4. No match
        return {
            "value": None,
            "confidence": 0.0,
            "source": "no_match",
            "profile_key": None,
            "fact_ids": [],
            "reason": f"No profile match for field '{field.label}'",
        }

    def get_canonical_questions(self) -> dict[str, str]:
        """Get canonical question keys for consistency ledger."""
        return {v: k for k, v in self.exact_rules.items()}
