"""
Pytest configuration and fixtures.
"""

import pytest
from pathlib import Path
import tempfile
import shutil


@pytest.fixture
def temp_dir():
    """Create a temporary directory for tests."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def sample_profile_data():
    """Sample profile data for testing."""
    return {
        "facts": [
            {
                "id": "proj.test.01",
                "type": "project",
                "text": "Built a REST API using FastAPI and PostgreSQL, handling 10k req/day with 99.9% uptime.",
                "tags": ["python", "fastapi", "postgresql", "rest api"],
                "source": "https://github.com/test/api",
                "date": "2026-06",
                "tools": ["FastAPI", "PostgreSQL", "Docker"],
                "outcome": "10k req/day, 99.9% uptime",
                "your_role": "Solo developer",
                "repo_url": "https://github.com/test/api",
            },
            {
                "id": "skill.python.01",
                "type": "skill",
                "text": "Python - 2 years, built 3 production APIs",
                "tags": ["python"],
                "source": "GitHub + project facts",
                "date": "2026-06",
                "proficiency": "Daily use for 2 years",
                "evidence_fact_ids": ["proj.test.01"],
            },
            {
                "id": "edu.test.01",
                "type": "education",
                "text": "B.Tech Computer Science, Test University",
                "tags": ["education"],
                "source": "University",
                "date": "2026-05",
                "institution": "Test University",
                "degree": "B.Tech",
                "branch": "Computer Science",
                "graduation_year": 2026,
                "graduation_month": 5,
                "cgpa": 8.0,
            },
        ],
        "skills": ["python", "fastapi", "postgresql", "docker", "sql"],
        "target_roles": ["SDE Intern", "Backend Intern"],
        "target_locations": ["India", "Remote"],
        "graduation_year": 2026,
        "graduation_month": 5,
        "degree_branch": "Computer Science",
        "cgpa": 8.0,
        "notice_period_days": 0,
        "availability_date": "2026-06-01",
        "linkedin_url": "https://linkedin.com/in/test",
        "github_url": "https://github.com/test",
        "portfolio_url": "https://test.dev",
    }


@pytest.fixture
def sample_job_data():
    """Sample job description data."""
    return {
        "id": "job_test_company_sde_001",
        "title": "Software Development Engineer Intern",
        "company": "Test Company",
        "location": "Bangalore, India",
        "type": "internship",
        "required_skills": ["Python", "REST APIs", "SQL", "Git"],
        "preferred_skills": ["FastAPI", "PostgreSQL", "Docker", "AWS"],
        "eligibility_rules": {
            "graduation_year": 2026,
            "degree_branch": "Computer Science",
            "min_cgpa": 7.0,
        },
        "deadline": "2026-12-31",
        "stipend": "₹50,000/month",
        "source_url": "https://example.com/job",
        "raw_text": "We are looking for an SDE Intern...",
    }


@pytest.fixture
def mock_llm_response():
    """Mock LLM response for testing."""
    return {
        "choices": [{
            "message": {
                "content": '{"professional_summary": "Test summary", "bullets": [], "skills_section": []}'
            }
        }]
    }


# Async fixture support
@pytest.fixture
def event_loop():
    """Create event loop for async tests."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()