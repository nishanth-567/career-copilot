"""
Job description parsing.

Extracts structured data from raw job description text using LLM + Pydantic validation.
Implements one-retry logic for schema compliance.
"""

import json
import re
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from .config import get_config
from .models import Job, JobType, EligibilityRule


class JobParseError(Exception):
    """Raised when job description cannot be parsed."""

    pass


# System prompt for job parsing
JOB_PARSER_PROMPT = """You are a precise job description parser. Extract structured data from the job posting.

RULES:
1. Extract ONLY what is explicitly stated in the posting. Never guess or infer.
2. If a field is not mentioned, use null (not empty string, not "unknown").
3. Skills: separate required vs preferred. Use exact phrasing from the posting.
4. Eligibility rules: capture graduation year, degree branch, CGPA cutoff, internship vs full-time, location/remote rules.
5. Return ONLY valid JSON matching the schema exactly. NO markdown, NO code fences, NO explanations, NO extra text.

FIELD GUIDANCE:
- id: Generate a stable ID like "job_company_role_001" (lowercase, underscores)
- title: Exact job title from posting
- company: Company name
- location: City, State, Country or "Remote" - null if not stated
- type: "internship" | "full_time" | "contract" | "unknown"
- required_skills: Array of strings explicitly listed as required
- preferred_skills: Array of strings explicitly listed as preferred/nice-to-have
- eligibility_rules: Object with any of: graduation_year, degree_branch, min_cgpa, position_type, location_rules
- deadline: ISO date (YYYY-MM-DD) if stated, else null
- stipend: Exact text if stated (e.g., "₹50,000/month"), else null
- source_url: URL if provided, else null
- raw_text: The full original text (provided separately)

OUTPUT FORMAT: Raw JSON only, starting with { and ending with }. No ```json, no ```, no explanations."""


def parse_job_description(
    raw_text: str,
    source_url: str | None = None,
    job_id: str | None = None,
) -> Job:
    """
    Parse a job description using LLM with Pydantic validation and one retry.

    Args:
        raw_text: Full job description text.
        source_url: Optional URL where job was found.
        job_id: Optional pre-generated ID.

    Returns:
        Validated Job instance.

    Raises:
        JobParseError: If parsing fails after retry.
    """
    config = get_config()

    # Import here to avoid circular imports
    from .llm_client import get_llm_client

    client = get_llm_client()

    # Prepare messages
    messages = [
        {"role": "system", "content": JOB_PARSER_PROMPT + "\nReturn valid JSON only."},
        {"role": "user", "content": f"Parse this job description:\n\n{raw_text}"},
    ]

    # Try once, then retry once with error feedback
    content = ""
    for attempt in range(2):
        try:
            response = client.chat_completion(
                messages=messages,
                temperature=config.llm.temperature,
                max_tokens=config.llm.max_tokens,
                response_format={"type": "json_object"} if config.llm.provider not in ("gemini", "groq", "ollama") else None,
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

            # Ensure required fields
            data["raw_text"] = raw_text
            if source_url:
                data["source_url"] = source_url
            if job_id:
                data["id"] = job_id
            elif "id" not in data or not data["id"]:
                # Generate ID from company and title
                company_slug = (data.get("company") or "unknown").lower().replace(" ", "_")
                title_slug = (data.get("title") or "unknown").lower().replace(" ", "_")
                data["id"] = f"job_{company_slug}_{title_slug}_001"

            # Validate with Pydantic
            job = Job(**data)
            return job

        except (json.JSONDecodeError, ValidationError) as e:
            if attempt == 0:
                # Retry with error feedback
                error_msg = str(e)
                messages.append({"role": "assistant", "content": content})
                messages.append({
                    "role": "user",
                    "content": f"The previous response failed validation: {error_msg}. "
                    f"Please fix and return valid JSON only."
                })
                continue
            raise JobParseError(f"Job parsing failed after retry: {e}") from e

    raise JobParseError("Unexpected parsing failure")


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


def parse_job_file(file_path: str | Path) -> Job:
    """Parse a job description from a text file."""
    path = Path(file_path)
    if not path.exists():
        raise JobParseError(f"Job file not found: {path}")

    raw_text = path.read_text(encoding="utf-8")
    return parse_job_description(raw_text, source_url=f"file://{path.absolute()}")


def load_jobs_from_dir(directory: str | Path) -> list[Job]:
    """Load all job descriptions from a directory of text files."""
    path = Path(directory)
    if not path.exists():
        return []

    jobs = []
    for file_path in sorted(path.glob("*.txt")):
        try:
            job = parse_job_file(file_path)
            jobs.append(job)
        except JobParseError as e:
            print(f"Warning: Failed to parse {file_path.name}: {e}")
    return jobs