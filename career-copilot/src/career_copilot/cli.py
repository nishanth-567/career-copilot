"""
CLI - Command-line interface for Career Copilot.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, TextColumn
from rich.syntax import Syntax
from rich.table import Table

from .analytics import OutcomeAnalytics
from .autofill import get_adapter_for_url
from .autofill.engine import run_autofill_sync
from .config import get_config
from .defense import generate_defense_pack
from .discovery import DiscoveryError, fetch_official_feed, save_postings
from .eligibility import check_eligibility
from .evidence import (
    analyze_github_repos_sync,
    build_skill_evidence,
)
from .gaps import analyze_skill_gaps
from .guard import TruthGuard
from .interview import InterviewPrepAgent
from .jobs import JobParseError, parse_job_file
from .ledger import ClaimLedger, ConsistencyLedger
from .match import match_job
from .models import Job
from .mutate import run_false_block_test, run_mutation_tests
from .personalized_ranking import (
    InsufficientRankingData,
    load_ranking_examples,
    make_holdout_split,
    train_and_evaluate_ranker,
)
from .profile import ProfileLoadError, load_profile
from .ranking_evaluation import (
    evaluate_ranking,
    load_relevance_labels,
    split_relevance_labels,
)
from .tailor import tailor_resume
from .tracker import ApplicationStatus, ApplicationTracker

app = typer.Typer(
    name="career-copilot",
    help="Personal job-application system with verified claims and measured Truth Guard",
    add_completion=False,
)
console = Console()


# --- Helper functions ---

def _get_profile():
    """Load profile with error handling."""
    try:
        return load_profile()
    except ProfileLoadError as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


def _print_job_summary(job: Job):
    """Print job summary."""
    console.print(Panel.fit(
        f"[bold]{job.title}[/bold] at [bold]{job.company}[/bold]\n"
        f"Location: {job.location or 'Not specified'}\n"
        f"Type: {job.type.value}\n"
        f"Required: {len(job.required_skills)} | Preferred: {len(job.preferred_skills)}",
        title=f"Job: {job.id}",
    ))


def _print_eligibility(result):
    """Print eligibility result."""
    status_colors = {
        "eligible": "green",
        "ineligible": "red",
        "unclear": "yellow",
    }
    color = status_colors.get(result.status.value, "white")
    console.print(f"Eligibility: [{color}]{result.status.value.upper()}[/{color}]")
    for rule in result.rules:
        rule_color = "green" if rule.passed else ("red" if rule.passed is False else "yellow")
        console.print(f"  [{rule_color}]• {rule.rule}: {rule.reason}[/{rule_color}]")


def _profile_to_autofill_data(profile) -> dict[str, str]:
    """Expose only values actually present in the user's verified profile."""
    data = {
        "graduation_year": str(profile.graduation_year),
        "graduation_month": str(profile.graduation_month),
        "degree_branch": profile.degree_branch,
        "notice_period_days": str(profile.notice_period_days),
    }
    if profile.cgpa is not None:
        data["cgpa"] = str(profile.cgpa)
    if profile.availability_date:
        data["availability_date"] = profile.availability_date
    personal = profile.personal
    full_name = personal.full_name or " ".join(
        part for part in (personal.first_name, personal.last_name) if part
    )
    contact = {
        "first_name": personal.first_name,
        "last_name": personal.last_name,
        "full_name": full_name,
        "email": personal.email,
        "phone": personal.phone,
    }
    data.update({key: value for key, value in contact.items() if value})
    for key in ("linkedin_url", "github_url", "portfolio_url"):
        value = getattr(profile, key)
        if value:
            data[key] = value
    for fact in profile.facts:
        if fact.type.value == "education":
            data.setdefault("university", fact.institution)
            data.setdefault("degree", fact.degree)
            break
    return data


# --- Commands ---

@app.command()
def init():
    """Initialize project: create sample profile and config."""
    config = get_config()

    # Create sample profile
    sample_path = Path(config.paths.sample_profile)
    if not sample_path.exists():
        sample_content = """# TEMPLATE ONLY: replace every placeholder before use.
# Keep the completed profile.yaml private and never commit it.
facts: []
skills: []
target_roles: []
target_locations: []
graduation_year: 2028
graduation_month: 5
degree_branch: "REPLACE_WITH_YOUR_BRANCH"
cgpa: null
notice_period_days: 0
availability_date: null
linkedin_url: null
github_url: null
portfolio_url: null
"""
        sample_path.write_text(sample_content)
        console.print(f"[green]Created[/green] {sample_path}")

    # Create directories
    for dir_name in ["data/jobs", "data/fixtures", "screenshots", "run_logs"]:
        Path(dir_name).mkdir(parents=True, exist_ok=True)

    console.print("[green]Project initialized![/green]")
    console.print("Next steps:")
    console.print("  1. Copy profile.sample.yaml to profile.yaml and fill in YOUR facts")
    console.print("  2. Set API keys in .env (copy from .env.example)")
    console.print("  3. Add job descriptions to data/jobs/")


@app.command()
def parse(
    job_file: Annotated[Path, typer.Argument(help="Path to job description text file")],
):
    """Parse a job description file."""
    try:
        job = parse_job_file(job_file)
        _print_job_summary(job)
        console.print(f"\nRequired skills: {', '.join(job.required_skills) or 'None'}")
        console.print(f"Preferred skills: {', '.join(job.preferred_skills) or 'None'}")
        console.print(f"Eligibility rules: {job.eligibility_rules}")
    except JobParseError as e:
        console.print(f"[red]Parse error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def discover(
    feed_url: Annotated[str, typer.Argument(help="User-supplied official HTTPS RSS, Atom, or JSON feed URL")],
    output_dir: Annotated[Path, typer.Option("--output-dir", help="Directory for discovered job text files")] = "data/jobs/discovered",
):
    """Read one provided official jobs feed; does not crawl job pages."""
    try:
        postings = fetch_official_feed(feed_url)
        saved = save_postings(postings, output_dir)
    except DiscoveryError as error:
        console.print(f"[red]Discovery failed:[/red] {error}")
        raise typer.Exit(1) from error
    console.print(f"Feed entries: {len(postings)}; new job files saved: {len(saved)}")
    console.print(f"Saved under: {output_dir}")


@app.command()
def run(
    job_file: Annotated[Path, typer.Argument(help="Path to job description text file")],
    output: Annotated[Optional[Path], typer.Option("--output", "-o", help="Output JSON file")] = None,
):
    """Run full pipeline: parse -> eligibility -> evidence -> match -> tailor -> guard."""
    with Progress(TextColumn("[progress.description]{task.description}"), console=console) as progress:
        # Load profile
        task = progress.add_task("Loading profile...", total=None)
        profile = _get_profile()
        progress.update(task, completed=True)

        # Parse job
        task = progress.add_task("Parsing job...", total=None)
        job = parse_job_file(job_file)
        progress.update(task, completed=True)
        _print_job_summary(job)

        # Eligibility
        task = progress.add_task("Checking eligibility...", total=None)
        eligibility = check_eligibility(job, profile)
        progress.update(task, completed=True)
        _print_eligibility(eligibility)

        if eligibility.is_ineligible:
            console.print("[red]Job is ineligible. Stopping.[/red]")
            raise typer.Exit(0)

        # Evidence
        task = progress.add_task("Building skill evidence...", total=None)
        skill_evidence = build_skill_evidence(
            profile,
            job.required_skills,
            job.preferred_skills,
            github_signals=analyze_github_repos_sync(profile),
        )
        progress.update(task, completed=True)

        # Show evidence summary
        table = Table(title="Skill Evidence")
        table.add_column("Skill")
        table.add_column("Level")
        table.add_column("Freshness")
        table.add_column("Fact IDs")
        for se in skill_evidence:
            if se.level.value != "missing" or se.skill in [normalize(s) for s in job.required_skills + job.preferred_skills]:
                table.add_row(se.skill, se.level.value, f"{se.freshness_weight:.2f}", ", ".join(se.fact_ids[:3]))
        console.print(table)

        # Match
        task = progress.add_task("Matching and ranking...", total=None)
        match_result = match_job(job, skill_evidence)
        progress.update(task, completed=True)

        console.print(f"\nMatch Score: [bold]{match_result.score:.2%}[/bold]")
        if match_result.why_not:
            console.print(f"Why not: {match_result.why_not}")

        # Tailor
        task = progress.add_task("Tailoring résumé...", total=None)
        resume = tailor_resume(job, match_result, skill_evidence, profile.facts)
        progress.update(task, completed=True)

        # Truth Guard
        task = progress.add_task("Running Truth Guard...", total=None)
        guard = TruthGuard(profile.facts)
        ledger = ClaimLedger()

        verified_bullets = []
        for bullet in resume.bullets:
            result = guard.verify(bullet.text, bullet.fact_ids, "bullet")
            entry = guard.create_ledger_entry(result, profile.compute_profile_hash(), job.id)
            ledger.add_entry(entry)

            status_color = {"accepted": "green", "flagged": "yellow", "rejected": "red"}.get(result.final_status, "white")
            console.print(f"  [{status_color}]{result.final_status.upper()}[/{status_color}] {bullet.text[:80]}...")

            if result.final_status == "accepted":
                verified_bullets.append(bullet)

        progress.update(task, completed=True)

        # Output
        console.print(f"\n[green]Pipeline complete![/green] {len(verified_bullets)}/{len(resume.bullets)} bullets verified.")

        if output:
            output_data = {
                "job": job.model_dump(),
                "eligibility": eligibility.model_dump(),
                "match": match_result.model_dump(),
                "resume": resume.model_dump(),
                "verified_bullets": [b.model_dump() for b in verified_bullets],
            }
            output.write_text(json.dumps(output_data, indent=2, default=str))
            console.print(f"Output saved to {output}")


@app.command()
def guard(
    bullet_text: Annotated[str, typer.Argument(help="Bullet text to verify")],
    fact_ids: Annotated[str, typer.Argument(help="Comma-separated fact IDs")],
):
    """Verify a single bullet through Truth Guard."""
    profile = _get_profile()
    guard = TruthGuard(profile.facts)
    fact_id_list = [f.strip() for f in fact_ids.split(",")]

    result = guard.verify(bullet_text, fact_id_list, "bullet")
    entry = guard.create_ledger_entry(result, profile.compute_profile_hash())

    console.print(Panel.fit(
        f"Text: {bullet_text}\n"
        f"Fact IDs: {fact_id_list}\n"
        f"Structure: {result.layer_results.get('structure', 'N/A').value}\n"
        f"Rules: {result.layer_results.get('rules', 'N/A').value}\n"
        f"Judge: {result.layer_results.get('judge', 'N/A').value}\n"
        f"[bold]Final: {result.final_status.upper()}[/bold]",
        title="Truth Guard Result",
    ))

    if result.unsupported_phrase:
        console.print(f"[red]Unsupported: {result.unsupported_phrase}[/red]")


@app.command()
def mutate(
    job_file: Annotated[Path, typer.Argument(help="Job file used for tailoring")],
):
    """Run mutation tests on Truth Guard."""
    profile = _get_profile()
    job = parse_job_file(job_file)

    # Build evidence and tailor (simplified)
    skill_evidence = build_skill_evidence(
        profile,
        job.required_skills,
        job.preferred_skills,
        github_signals=analyze_github_repos_sync(profile),
    )
    match_result = match_job(job, skill_evidence)
    resume = tailor_resume(job, match_result, skill_evidence, profile.facts)

    guard = TruthGuard(profile.facts)

    console.print("Running mutation tests...")
    results = run_mutation_tests(resume.bullets, profile.facts, guard)

    table = Table(title="Mutation Test Results")
    table.add_column("Mutation Type")
    table.add_column("Total")
    table.add_column("Caught")
    table.add_column("Catch Rate")

    for mut_type, data in results.items():
        table.add_row(mut_type, str(data["total"]), str(data["caught"]), f"{data['catch_rate']:.1%}")

    console.print(table)

    # False block test
    fb = run_false_block_test(resume.bullets, profile.facts, guard)
    console.print(f"\nFalse-block rate: {fb['false_block_rate']:.1%} ({fb['blocked']}/{fb['total']})")


@app.command()
def gaps(
    jobs_dir: Annotated[Path, typer.Option("--jobs-dir", help="Directory with job files")] = "data/jobs",
    min_jobs: Annotated[int, typer.Option("--min-jobs", help="Minimum jobs requiring skill")] = 2,
):
    """Analyze skill gaps across jobs."""
    profile = _get_profile()

    # Load all jobs
    jobs = []
    for job_file in sorted(jobs_dir.glob("*.txt")):
        try:
            jobs.append(parse_job_file(job_file))
        except JobParseError:
            continue

    if not jobs:
        console.print("[yellow]No jobs found[/yellow]")
        return

    # Build evidence and match for each
    skill_evidence = build_skill_evidence(
        profile,
        [],  # Will be populated per job
        [],
        github_signals=analyze_github_repos_sync(profile),
    )

    match_results = []
    for job in jobs:
        job_evidence = build_skill_evidence(
            profile,
            job.required_skills,
            job.preferred_skills,
            github_signals=analyze_github_repos_sync(profile),
        )
        match_results.append(match_job(job, job_evidence))

    # Analyze gaps
    gap_analysis = analyze_skill_gaps(jobs, match_results, skill_evidence, min_jobs)

    console.print(f"\n[bold]Skill Gaps (required by ≥{min_jobs} jobs):[/bold]")
    for gap in gap_analysis:
        console.print(f"\n  [cyan]{gap['skill']}[/cyan] — {gap['job_count']} jobs")
        brief = gap['project_brief']
        console.print(f"    Objective: {brief['objective']}")
        console.print(f"    Scope: {brief['suggested_scope']}")
        console.print(f"    Finish line: Build -> Test -> Deploy -> Document")


@app.command()
def track(
    action: Annotated[str, typer.Argument(help="Action: add, update, list, stats")],
    job_id: Annotated[Optional[str], typer.Option("--job-id")] = None,
    status: Annotated[Optional[str], typer.Option("--status")] = None,
    notes: Annotated[Optional[str], typer.Option("--notes")] = None,
    resume: Annotated[Optional[str], typer.Option("--resume")] = None,
    resume_version: Annotated[Optional[str], typer.Option("--resume-version", help="Version identifier for the résumé used")] = None,
    job_type: Annotated[Optional[str], typer.Option("--job-type", help="Internship, full_time, or contract")] = None,
    portal: Annotated[Optional[str], typer.Option("--portal")] = None,
    limit: Annotated[int, typer.Option("--limit", help="Max results")] = 20,
):
    """Track applications."""
    tracker = ApplicationTracker()

    if action == "add":
        if not job_id:
            console.print("[red]--job-id required for add[/red]")
            raise typer.Exit(1)
        app = tracker.add_application(
            job_id=job_id,
            resume_file=resume,
            status=ApplicationStatus(status) if status else ApplicationStatus.SAVED,
            notes=notes or "",
            portal=portal,
            resume_version=resume_version,
            job_type=job_type,
        )
        console.print(f"[green]Added application:[/green] {app.id}")

    elif action == "update":
        if not job_id:
            console.print("[red]--job-id required for update[/red]")
            raise typer.Exit(1)
        # Find latest application for job
        apps = tracker.get_applications_for_job(job_id)
        if not apps:
            console.print("[red]No application found for job[/red]")
            raise typer.Exit(1)
        app = tracker.update_application(
            apps[0].id,
            status=ApplicationStatus(status) if status else None,
            notes=notes,
            resume_file=resume,
            resume_version=resume_version,
            job_type=job_type,
        )
        console.print(f"[green]Updated:[/green] {app.id} -> {app.status.value}")

    elif action == "list":
        apps = tracker.list_applications(limit=limit)
        table = Table(title="Applications")
        table.add_column("ID")
        table.add_column("Job ID")
        table.add_column("Date")
        table.add_column("Status")
        table.add_column("Portal")
        table.add_column("Notes")
        for app in apps:
            table.add_row(
                app.id[:20], app.job_id, app.date_applied.strftime("%Y-%m-%d"),
                app.status.value, app.portal or "", app.notes[:40]
            )
        console.print(table)

    elif action == "stats":
        stats = tracker.get_stats()
        console.print(f"Total: {stats['total']}")
        console.print(f"By status: {stats['by_status']}")
        console.print(f"By portal: {stats['by_portal']}")

    else:
        console.print(f"[red]Unknown action: {action}[/red]")


@app.command()
def autofill(
    job_file: Annotated[Path, typer.Argument(help="Job description file")],
    url: Annotated[str, typer.Argument(help="Application form URL")],
):
    """Run autofill on a job application form."""
    profile = _get_profile()
    job = parse_job_file(job_file)

    adapter = get_adapter_for_url(url)
    if not adapter:
        console.print("[red]No adapter for this URL[/red]")
        raise typer.Exit(1)

    console.print(f"Using {adapter.portal_name} adapter...")

    profile_data = _profile_to_autofill_data(profile)
    run = run_autofill_sync(adapter, url, profile_data, job.id, dry_run=True)

    console.print(f"\nAutofill Run: {run.id}")
    console.print(f"Fields filled: {len(run.fields_filled)}")
    console.print(f"Fields skipped: {len(run.fields_skipped)}")
    console.print(f"Confidence: {run.confidence:.1%}")
    console.print("Filled fields (values withheld):")
    for field in run.fields_filled:
        console.print(f"  • {field['label']} — {field['confidence']:.0%} confidence")
    if run.screenshot_path:
        console.print(f"Screenshot: {run.screenshot_path}")

    if run.fields_skipped:
        console.print("\n[yellow]Skipped fields:[/yellow]")
        for f in run.fields_skipped:
            console.print(f"  • {f['label']}: {f['reason']}")
    console.print("Review the visible form and screenshot yourself. Career Copilot never submits.")


@app.command()
def eval(
    jobs_dir: Annotated[Path, typer.Option("--jobs-dir", help="Directory with job files")] = "data/jobs",
    labels_path: Annotated[Path, typer.Option("--labels", help="Job labels YAML")] = Path("data/labels.yaml"),
    output: Annotated[Optional[Path], typer.Option("--output", "-o", help="Optional readiness report JSON")] = None,
):
    """Check evaluation-data readiness without parsing jobs or contacting external services."""
    try:
        relevance_labels = load_relevance_labels(labels_path)
        job_file_count = sum(1 for _ in jobs_dir.glob("*.txt")) if jobs_dir.exists() else 0
    except (OSError, TypeError, ValueError) as error:
        console.print(f"[red]Could not inspect evaluation inputs:[/red] {error}")
        raise typer.Exit(1) from error

    distribution = {
        str(level): sum(value == level for value in relevance_labels.values())
        for level in range(4)
    }
    ranking_ready = False
    readiness_reason = "No eligible labeled jobs are available."
    try:
        examples = load_ranking_examples(labels_path)
        make_holdout_split(examples, seed=42)
        ranking_ready = True
        readiness_reason = "Labels support a grouped training/holdout split."
    except InsufficientRankingData as error:
        readiness_reason = str(error)
    except (OSError, TypeError, ValueError) as error:
        readiness_reason = f"Ranking labels need correction: {error}"

    report = {
        "job_description_files": job_file_count,
        "relevance_labeled_jobs": len(relevance_labels),
        "relevance_distribution": distribution,
        "ranking_training_ready": ranking_ready,
        "ranking_readiness_reason": readiness_reason,
        "product_metrics_computed": False,
        "note": (
            "This is a data-readiness check, not a quality evaluation. "
            "Use ranking-eval with a current-matcher baseline for held-out ranking metrics. "
            "Truth Guard, eligibility, portal, and outcome metrics still require labeled "
            "real-world examples and manual ratings."
        ),
    }
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2), encoding="utf-8")
        console.print(f"Readiness report saved to {output}")
    console.print(Syntax(json.dumps(report, indent=2), "json"))


@app.command("ranking-eval")
def ranking_eval(
    labels_path: Annotated[Path, typer.Option("--labels", help="YAML job labels")] = Path("data/labels.yaml"),
    baseline_ranking: Annotated[
        Optional[Path],
        typer.Option("--baseline-ranking", help="JSON array of job IDs in baseline rank order"),
    ] = None,
    k: Annotated[int, typer.Option("--k", min=1, help="Ranking cutoff")] = 10,
    test_fraction: Annotated[
        float,
        typer.Option("--test-fraction", min=0.01, max=0.99, help="Held-out label fraction"),
    ] = 0.2,
    seed: Annotated[int, typer.Option("--seed", help="Reproducible split seed")] = 42,
):
    """Validate relevance labels and optionally score a held-out ranking."""
    try:
        relevance_labels = load_relevance_labels(labels_path)
    except (OSError, TypeError, ValueError) as error:
        console.print(f"[red]Could not load relevance labels:[/red] {error}")
        raise typer.Exit(1) from error

    console.print(f"Relevance-labeled jobs: {len(relevance_labels)}")
    if len(relevance_labels) < 2:
        console.print(
            "[yellow]Model quality cannot be assessed yet. Add relevance labels to at least "
            "two jobs; a larger held-out set is needed for meaningful evidence.[/yellow]"
        )
        return

    try:
        _, test_labels = split_relevance_labels(relevance_labels, test_fraction, seed)
    except ValueError as error:
        console.print(f"[red]Cannot create evaluation split:[/red] {error}")
        raise typer.Exit(1) from error
    console.print(f"Held-out jobs: {len(test_labels)} (seed={seed})")

    if baseline_ranking is None:
        console.print(
            "[yellow]No baseline predictions supplied; no quality metrics computed. "
            "This command does not train a ranker.[/yellow]"
        )
        return

    try:
        predictions = json.loads(baseline_ranking.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        console.print(f"[red]Could not load baseline ranking:[/red] {error}")
        raise typer.Exit(1) from error
    if not isinstance(predictions, list) or not all(isinstance(item, str) for item in predictions):
        console.print("[red]Baseline ranking must be a JSON array of job ID strings.[/red]")
        raise typer.Exit(1)

    try:
        metrics = evaluate_ranking(predictions, test_labels, k=k)
    except ValueError as error:
        console.print(f"[red]Could not score baseline ranking:[/red] {error}")
        raise typer.Exit(1) from error
    console.print(f"Baseline held-out metrics: {json.dumps(metrics, sort_keys=True)}")


@app.command("ranking-train")
def ranking_train(
    labels_path: Annotated[Path, typer.Option("--labels", help="YAML job labels")] = Path("data/labels.yaml"),
    baseline_ranking: Annotated[
        Optional[Path],
        typer.Option("--baseline-ranking", help="JSON array of current-matcher job IDs in rank order"),
    ] = None,
    output: Annotated[
        Optional[Path],
        typer.Option("--output", "-o", help="Optional JSON model and held-out evaluation report"),
    ] = None,
    k: Annotated[int, typer.Option("--k", min=1, help="Ranking cutoff")] = 10,
    seed: Annotated[int, typer.Option("--seed", help="Reproducible split seed")] = 42,
):
    """Train an offline personalized ranker and compare it with the current matcher."""
    try:
        examples = load_ranking_examples(labels_path)
        make_holdout_split(examples, seed)
    except InsufficientRankingData as error:
        console.print(f"[yellow]Training declined: {error}[/yellow]")
        raise typer.Exit(2) from error
    except (OSError, TypeError, ValueError) as error:
        console.print(f"[red]Could not load ranking training data:[/red] {error}")
        raise typer.Exit(1) from error

    if baseline_ranking is None:
        console.print(
            "[red]--baseline-ranking is required. Supply a JSON array containing the current "
            "matcher’s job IDs in rank order.[/red]"
        )
        raise typer.Exit(1)
    try:
        baseline_ids = json.loads(baseline_ranking.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        console.print(f"[red]Could not load baseline ranking:[/red] {error}")
        raise typer.Exit(1) from error
    if not isinstance(baseline_ids, list) or not all(isinstance(item, str) for item in baseline_ids):
        console.print("[red]Baseline ranking must be a JSON array of job ID strings.[/red]")
        raise typer.Exit(1)

    try:
        report = train_and_evaluate_ranker(examples, baseline_ids, k=k, seed=seed)
    except (InsufficientRankingData, ValueError) as error:
        console.print(f"[red]Could not train or evaluate ranker:[/red] {error}")
        raise typer.Exit(1) from error

    console.print(
        f"Training jobs: {len(report['split']['train_job_ids'])}; "
        f"held-out jobs: {len(report['split']['test_job_ids'])} (seed={seed})"
    )
    console.print(f"Baseline held-out metrics: {json.dumps(report['baseline_metrics'], sort_keys=True)}")
    console.print(f"Learned held-out metrics: {json.dumps(report['learned_metrics'], sort_keys=True)}")
    console.print(
        "[dim]Evaluation only: eligibility decisions, baseline explanations, and application "
        "actions are unchanged.[/dim]"
    )
    if output:
        output.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        console.print(f"Model and evaluation report saved to {output}")


@app.command()
def ledger(
    action: Annotated[str, typer.Argument(help="Action: show, stats, replay")],
    entry_id: Annotated[Optional[str], typer.Option("--id")] = None,
    profile_hash: Annotated[Optional[str], typer.Option("--profile-hash")] = None,
):
    """View claim ledger."""
    ledger = ClaimLedger()

    if action == "show":
        if not entry_id:
            console.print("[red]--id required for show[/red]")
            raise typer.Exit(1)
        entry = ledger.get_entry(entry_id)
        if entry:
            console.print(Syntax(json.dumps(entry.to_dict(), indent=2, default=str), "json"))
        else:
            console.print("[red]Entry not found[/red]")

    elif action == "stats":
        stats = ledger.get_stats()
        console.print(f"Total entries: {stats['total_entries']}")
        console.print(f"By status: {stats['by_status']}")
        console.print(f"By type: {stats['by_type']}")

    elif action == "replay":
        if not profile_hash:
            console.print("[red]--profile-hash required for replay[/red]")
            raise typer.Exit(1)
        profile = _get_profile()
        results = ledger.replay_against_guard(profile_hash, TruthGuard(profile.facts))
        if not results:
            console.print("[yellow]No ledger entries found for that profile hash.[/yellow]")
            return
        for entry, result in results:
            console.print(
                f"{entry.id}: {entry.final_status} -> {result.final_status.value}"
            )

    else:
        console.print(f"[red]Unknown action: {action}[/red]")


@app.command()
def consistency(
    action: Annotated[str, typer.Argument(help="Action: show, contradictions")],
):
    """View consistency ledger."""
    cl = ConsistencyLedger()

    if action == "show":
        answers = cl.get_all_canonical()
        table = Table(title="Canonical Answers")
        table.add_column("Key")
        table.add_column("Value")
        table.add_column("Source App")
        table.add_column("Verified")
        for key, ans in answers.items():
            table.add_row(key, ans.value, ans.source_application, "✓" if ans.verified else "✗")
        console.print(table)

    elif action == "contradictions":
        contradictions = cl.get_contradictions()
        if contradictions:
            for c in contradictions:
                console.print(f"[red]Contradiction:[/red] {c}")
        else:
            console.print("[green]No contradictions detected[/green]")

    else:
        console.print(f"[red]Unknown action: {action}[/red]")


@app.command()
def defense(
    job_file: Annotated[Path, typer.Argument(help="Job description file")],
):
    """Generate interview defense pack."""
    profile = _get_profile()
    job = parse_job_file(job_file)

    skill_evidence = build_skill_evidence(
        profile,
        job.required_skills,
        job.preferred_skills,
        github_signals=analyze_github_repos_sync(profile),
    )
    match_result = match_job(job, skill_evidence)
    resume = tailor_resume(job, match_result, skill_evidence, profile.facts)

    guard = TruthGuard(profile.facts)
    defense_cards = generate_defense_pack(resume.bullets, profile.facts, guard)

    for card in defense_cards:
        console.print(Panel.fit(
            f"Bullet: {resume.bullets[0].text if resume.bullets else 'N/A'}\n"
            f"Questions: {len(card.questions)}\n"
            f"Thin facts: {len(card.thin_facts)}",
            title=f"Defense Card: {card.bullet_id}",
        ))
        for q, a in card.draft_answers.items():
            console.print(f"  [bold]{q}:[/bold] {a[:100]}...")


@app.command()
def interview(
    job_file: Annotated[Path, typer.Argument(help="Job description file")],
):
    """Build an interview preparation plan from a job and verified profile."""
    profile = _get_profile()
    job = parse_job_file(job_file)
    evidence = build_skill_evidence(
        profile,
        job.required_skills,
        job.preferred_skills,
        github_signals=analyze_github_repos_sync(profile),
    )
    match_result = match_job(job, evidence)
    resume = tailor_resume(job, match_result, evidence, profile.facts)
    guard = TruthGuard(profile.facts)
    cards = generate_defense_pack(resume.bullets, profile.facts, guard)
    plan = InterviewPrepAgent().build_prep_plan(job, match_result, evidence, cards)
    console.print(Syntax(json.dumps(plan, indent=2, default=str), "json"))


@app.command("interview-score")
def interview_score(
    question: Annotated[str, typer.Option("--question", help="Practice question")],
    answer: Annotated[str, typer.Option("--answer", help="Your answer")],
    fact_ids: Annotated[Optional[list[str]], typer.Option("--fact-id", help="Profile fact ID; repeat for multiple facts")] = None,
):
    """Review a mock interview answer against explicitly cited profile facts."""
    profile = _get_profile()
    result = InterviewPrepAgent().score_mock_answer(
        question,
        answer,
        profile.facts,
        fact_ids or [],
    )
    console.print(Syntax(json.dumps(result, indent=2), "json"))


@app.command()
def analytics(
    days: Annotated[Optional[int], typer.Option("--days", min=1, help="Limit to recent days")] = None,
    output_csv: Annotated[Optional[Path], typer.Option("--csv", help="Export tracker data to CSV")] = None,
):
    """Summarize application outcomes by status, job type, résumé version, and portal."""
    report = OutcomeAnalytics()
    try:
        summary = report.get_summary(days)
    except ValueError as error:
        console.print(f"[red]Analytics error:[/red] {error}")
        raise typer.Exit(1) from error
    if output_csv:
        report.export_csv(str(output_csv))
        console.print(f"CSV exported to {output_csv}")
    console.print(Syntax(json.dumps(summary, indent=2, default=str), "json"))


@app.command()
def cleanup(
    older_than: Annotated[str, typer.Option("--older-than", help="Delete files older than (e.g., 30d, 7d)")] = "30d",
):
    """Clean up old screenshots and run logs."""
    # Parse duration
    import re
    match = re.match(r"(\d+)([dw])", older_than)
    if not match:
        console.print("[red]Invalid format. Use e.g., 30d, 7d[/red]")
        raise typer.Exit(1)

    days = int(match.group(1))
    cutoff = datetime.utcnow() - timedelta(days=days)

    screenshots_dir = Path("screenshots")
    logs_dir = Path("run_logs")

    deleted = 0
    for dir_path in [screenshots_dir, logs_dir]:
        if dir_path.exists():
            for file in dir_path.iterdir():
                if file.is_file():
                    mtime = datetime.fromtimestamp(file.stat().st_mtime)
                    if mtime < cutoff:
                        file.unlink()
                        deleted += 1

    console.print(f"[green]Deleted {deleted} files older than {days} days[/green]")


# Import at bottom
from .evidence import normalize_skill as normalize

if __name__ == "__main__":
    app()
