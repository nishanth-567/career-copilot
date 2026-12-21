import json
from types import SimpleNamespace

from typer.testing import CliRunner

from career_copilot.cli import _profile_to_autofill_data, app
from career_copilot.interview import InterviewPrepAgent
from career_copilot.models import Profile


def test_autofill_profile_mapping_never_invents_missing_contact_data():
    profile = Profile(
        facts=[],
        graduation_year=2027,
        graduation_month=5,
        degree_branch="Computer Science",
        cgpa=None,
    )

    data = _profile_to_autofill_data(profile)

    assert data["graduation_year"] == "2027"
    assert "full_name" not in data
    assert "email" not in data
    assert "phone" not in data
    assert "cgpa" not in data


def test_interview_score_requires_explicit_fact_citations():
    result = InterviewPrepAgent().score_mock_answer(
        "Describe your project",
        "I built a project.",
        [SimpleNamespace(id="proj.test.01")],
    )

    assert result["fact_alignment"] == "unverified"
    assert "--fact-id" in result["suggestions"]


def test_cli_exposes_remaining_workflow_commands():
    result = CliRunner().invoke(app, ["--help"])

    assert result.exit_code == 0
    assert "discover" in result.stdout
    assert "analytics" in result.stdout
    assert "interview" in result.stdout
    assert "interview-score" in result.stdout


def test_eval_reports_readiness_without_claiming_product_metrics(tmp_path):
    labels = tmp_path / "labels.yaml"
    labels.write_text(
        "job-1:\n"
        "  relevance: 3\n"
        "  company: Example\n"
        "  job_title: Intern\n"
        "  required_skills:\n"
        "    Python: demonstrated\n",
        encoding="utf-8",
    )
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    (jobs / "job-1.txt").write_text("private job text", encoding="utf-8")
    (jobs / "notes.md").write_text("not a job description", encoding="utf-8")
    report_path = tmp_path / "reports" / "readiness.json"

    result = CliRunner().invoke(
        app,
        [
            "eval",
            "--jobs-dir",
            str(jobs),
            "--labels",
            str(labels),
            "--output",
            str(report_path),
        ],
    )

    assert result.exit_code == 0, result.stdout
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["job_description_files"] == 1
    assert report["relevance_labeled_jobs"] == 1
    assert report["ranking_training_ready"] is False
    assert report["product_metrics_computed"] is False
    assert "private job text" not in result.stdout
