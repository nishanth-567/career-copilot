#!/usr/bin/env python3
"""
Helper script to label job descriptions for evaluation.
Run: python scripts/label_jobs.py
"""

from pathlib import Path
from typing import Any

import yaml

from career_copilot.jobs import parse_job_file
from career_copilot.profile import load_profile


def _collect_skill_labels(
    skills: list[str],
    existing_levels: Any,
    profile_skills: set[str],
) -> dict[str, str]:
    """Keep valid prior ratings and prompt for missing requirement evidence."""
    existing = existing_levels if isinstance(existing_levels, dict) else {}
    labeled = {}
    for skill in skills:
        prior_level = existing.get(skill)
        if prior_level in ("demonstrated", "claimed", "missing"):
            labeled[skill] = prior_level
            continue

        default = "demonstrated" if skill.lower() in profile_skills else "missing"
        level = input(f"  {skill} (demonstrated/claimed/missing) [{default}]: ").strip().lower()
        if level not in ("demonstrated", "claimed", "missing"):
            level = default
        labeled[skill] = level
    return labeled


def main():
    jobs_dir = Path("data/jobs")
    labels_path = Path("data/labels.yaml")

    if not jobs_dir.exists():
        print(f"Jobs directory not found: {jobs_dir}")
        return

    job_files = sorted(jobs_dir.glob("*.txt"))
    if not job_files:
        print("No job files found in data/jobs/")
        return

    # Load existing labels
    labels = {}
    if labels_path.exists():
        with open(labels_path) as f:
            labels = yaml.safe_load(f) or {}

    # Load profile for skill reference
    try:
        profile = load_profile()
        print(f"Loaded profile with skills: {profile.skills}")
    except Exception:
        profile = None
        print("Could not load profile - continuing without skill reference")

    print(f"\nFound {len(job_files)} job files to label.")
    print(
        "For each job, you'll label: required skills, your evidence level, "
        "eligibility, and ranking."
    )
    print("Press Ctrl+C to save and exit at any time.\n")

    try:
        for i, job_file in enumerate(job_files):
            job_id = job_file.stem
            existing_label = labels.get(job_id)
            if existing_label and all(
                field in existing_label
                for field in ("relevance", "required_skills", "preferred_skills", "eligibility")
            ):
                print(f"[{i+1}/{len(job_files)}] {job_id} - already labeled, skipping")
                continue
            if existing_label:
                if not isinstance(existing_label, dict):
                    raise ValueError(f"Existing labels for {job_id} must be a mapping.")
                print(f"[{i+1}/{len(job_files)}] {job_id} - completing missing labels")

            print(f"\n{'='*60}")
            print(f"[{i+1}/{len(job_files)}] Labeling: {job_id}")
            print(f"{'='*60}")

            # Parse job
            try:
                job = parse_job_file(job_file)
                print(f"\nJob: {job.title} at {job.company}")
                print(f"Type: {job.type.value}")
                print(f"Required: {job.required_skills}")
                print(f"Preferred: {job.preferred_skills}")
                print(f"Eligibility rules: {job.eligibility_rules}")
                print(f"\nRaw text preview:\n{job.raw_text[:500]}...")
            except Exception as e:
                print(f"Failed to parse: {e}")
                continue

            profile_skills = (
                {skill.lower() for skill in profile.skills}
                if profile
                else set()
            )

            # Preserve existing evidence judgments and ask only for missing ones.
            print("\n--- Required Skills ---")
            labeled_required = _collect_skill_labels(
                job.required_skills,
                (existing_label or {}).get("required_skills", {}),
                profile_skills,
            )

            # Label preferred skills
            print("\n--- Preferred Skills ---")
            labeled_preferred = _collect_skill_labels(
                job.preferred_skills,
                (existing_label or {}).get("preferred_skills", {}),
                profile_skills,
            )

            # Eligibility judgment
            print("\n--- Eligibility ---")
            elig = (existing_label or {}).get("eligibility")
            if elig not in ("eligible", "ineligible", "unclear"):
                elig = input(
                    "Your judgment (eligible/ineligible/unclear) [eligible]: "
                ).strip().lower()
                if elig not in ("eligible", "ineligible", "unclear"):
                    elig = "eligible"

            relevance = (existing_label or {}).get("relevance")
            if isinstance(relevance, bool) or relevance not in (0, 1, 2, 3):
                while True:
                    relevance_input = input(
                        "Overall relevance (0=not relevant, 1=weak, 2=good, 3=strong): "
                    ).strip()
                    if relevance_input in {"0", "1", "2", "3"}:
                        relevance = int(relevance_input)
                        break
                    print("Enter 0, 1, 2, or 3.")

            updated_label = existing_label or {}
            updated_label.update({
                "job_title": job.title,
                "company": job.company,
                "required_skills": labeled_required,
                "preferred_skills": labeled_preferred,
                "eligibility": elig,
                "relevance": relevance,
            })
            labels[job_id] = updated_label

            # Save progress
            with open(labels_path, "w") as f:
                yaml.dump(labels, f, sort_keys=False)
            print(f"  Saved progress ({len(labels)} jobs labeled)")

    except KeyboardInterrupt:
        print("\n\nInterrupted. Progress saved.")

    # Final ranking
    print("\n--- Final Ranking ---")
    print("Rank the jobs you'd most want (top 10). Enter job IDs in order.")
    labeled_jobs = list(labels.keys())
    print(f"Labeled jobs: {', '.join(labeled_jobs)}")

    ranking_input = input("Top 10 job IDs (comma-separated): ").strip()
    if ranking_input:
        ranking = [j.strip() for j in ranking_input.split(",") if j.strip()]
        labels["_ranking"] = ranking[:10]
        with open(labels_path, "w") as f:
            yaml.dump(labels, f, sort_keys=False)
        print(f"Saved ranking: {labels['_ranking']}")

    print(f"\nDone! Labels saved to {labels_path}")
    print(f"Total labeled: {len([k for k in labels if not k.startswith('_')])} jobs")


if __name__ == "__main__":
    main()
