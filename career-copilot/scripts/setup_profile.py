#!/usr/bin/env python3
"""
Helper script to create profile.yaml interactively.
Run: python scripts/setup_profile.py
"""

import yaml
from pathlib import Path
from datetime import datetime


def prompt_with_default(prompt: str, default: str = "") -> str:
    """Prompt user with default value."""
    if default:
        result = input(f"{prompt} [{default}]: ").strip()
        return result if result else default
    return input(f"{prompt}: ").strip()


def prompt_list(prompt: str) -> list[str]:
    """Prompt for comma-separated list."""
    result = input(f"{prompt} (comma-separated): ").strip()
    return [x.strip() for x in result.split(",") if x.strip()]


def main():
    print("=" * 60)
    print("Career Copilot Profile Setup")
    print("=" * 60)
    print("This script helps you create profile.yaml interactively.")
    print("Every fact must be verifiable - you should be able to defend it in an interview.")
    print()

    # Check if profile.yaml exists
    profile_path = Path("profile.yaml")
    if profile_path.exists():
        overwrite = input("profile.yaml already exists. Overwrite? (y/N): ").strip().lower()
        if overwrite != 'y':
            print("Aborted.")
            return

    # Collect basic info
    print("\n--- Basic Info ---")
    full_name = prompt_with_default("Full name")
    email = prompt_with_default("Email")
    phone = prompt_with_default("Phone (with country code)", "+91-")
    linkedin = prompt_with_default("LinkedIn URL", "https://linkedin.com/in/")
    github = prompt_with_default("GitHub URL", "https://github.com/")
    portfolio = prompt_with_default("Portfolio URL", "https://")

    print("\n--- Education ---")
    institution = prompt_with_default("University/Institute")
    degree = prompt_with_default("Degree (e.g., B.Tech)")
    branch = prompt_with_default("Branch/Major", "Computer Science")
    grad_year = int(prompt_with_default("Graduation year", "2026"))
    grad_month = int(prompt_with_default("Graduation month (1-12)", "5"))
    cgpa_str = prompt_with_default("CGPA (optional)", "")
    cgpa = float(cgpa_str) if cgpa_str else None

    print("\n--- Target Roles & Locations ---")
    target_roles = prompt_list("Target roles (e.g., AI/ML Intern, SDE Intern)")
    target_locations = prompt_list("Target locations (e.g., India, Remote, Bangalore)")

    print("\n--- Availability ---")
    notice_days = int(prompt_with_default("Notice period (days)", "0"))
    avail_date = prompt_with_default("Earliest start date (YYYY-MM-DD)", "2026-06-01")

    # Collect projects
    print("\n--- Projects (at least 1) ---")
    print("For each project, provide: what you built, tools used, measurable outcome.")
    projects = []
    while True:
        print(f"\nProject {len(projects) + 1}:")
        name = prompt_with_default("Project name/slug (e.g., rag_pipeline)")
        if not name:
            break

        desc = prompt_with_default("What did you build? (one sentence you can defend)")
        tools = prompt_list("Tools/technologies used (comma-separated)")
        outcome = prompt_with_default("Measurable outcome (numbers you can verify)")
        role = prompt_with_default("Your role", "Solo developer")
        repo = prompt_with_default("GitHub repo URL (optional)")
        demo = prompt_with_default("Live demo URL (optional)")
        date = prompt_with_default("Completion date (YYYY-MM)", datetime.now().strftime("%Y-%m"))
        tags = prompt_list("Tags (comma-separated)")

        projects.append({
            "id": f"proj.{name}.{len(projects)+1:02d}",
            "type": "project",
            "text": f"Built {desc.lower()}, with {outcome}.",
            "tags": tags,
            "source": repo or "GitHub repository",
            "date": date,
            "tools": tools,
            "outcome": outcome,
            "your_role": role,
            "repo_url": repo if repo else None,
            "demo_url": demo if demo else None,
        })

        more = input("Add another project? (y/N): ").strip().lower()
        if more != 'y':
            break

    # Collect skills
    print("\n--- Skills ---")
    print("List skills you want to claim. Each should have evidence from projects above.")
    skill_inputs = prompt_list("Skills (comma-separated, e.g., python, pytorch, sql, docker)")

    skills = []
    for i, skill in enumerate(skill_inputs):
        # Find supporting project
        evidence = [p["id"] for p in projects if skill.lower() in " ".join(p["tags"]).lower()]
        skills.append({
            "id": f"skill.{skill.replace(' ', '_')}.{i+1:02d}",
            "type": "skill",
            "text": f"{skill.title()} - describe your proficiency",
            "tags": [skill],
            "source": "Project facts" if evidence else "Self-reported",
            "date": datetime.now().strftime("%Y-%m"),
            "proficiency": "Add your proficiency description",
            "evidence_fact_ids": evidence,
        })

    # Build profile dict
    profile = {
        "facts": projects + skills,
        "skills": skill_inputs,
        "target_roles": target_roles,
        "target_locations": target_locations,
        "graduation_year": grad_year,
        "graduation_month": grad_month,
        "degree_branch": branch,
        "cgpa": cgpa,
        "notice_period_days": notice_days,
        "availability_date": avail_date,
        "linkedin_url": linkedin,
        "github_url": github,
        "portfolio_url": portfolio,
    }

    # Add education fact
    profile["facts"].insert(0, {
        "id": f"edu.{degree.lower().replace('.', '')}_{branch.lower().replace(' ', '_')}.01",
        "type": "education",
        "text": f"{degree} {branch}, {institution}",
        "tags": ["education"],
        "source": "University records",
        "date": f"{grad_year}-{grad_month:02d}",
        "institution": institution,
        "degree": degree,
        "branch": branch,
        "graduation_year": grad_year,
        "graduation_month": grad_month,
        "cgpa": cgpa,
    })

    # Write profile.yaml
    with open("profile.yaml", "w") as f:
        yaml.dump(profile, f, sort_keys=False, default_flow_style=False)

    print("\n" + "=" * 60)
    print("✓ profile.yaml created successfully!")
    print("=" * 60)
    print("Next steps:")
    print("1. Review profile.yaml and verify every fact is accurate")
    print("2. Add more detail to skill proficiency descriptions")
    print("3. Set up .env with your API keys (copy from .env.example)")
    print("4. Add job descriptions to data/jobs/")
    print("5. Run: career-copilot run --job-file data/jobs/your_job.txt")


if __name__ == "__main__":
    main()