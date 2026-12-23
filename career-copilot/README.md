# Career Copilot

> A personal job-application system that writes only what your verified profile supports, proves its claims with measured tests, and autofills applications on several portals for your approval.

## Overview

Career Copilot is a local Python CLI tool for analyzing job descriptions, checking eligibility, ranking evidenced skills, and producing fact-checked résumé drafts. Its Python autofill adapters support Greenhouse, Lever, Ashby, and a best-effort Workday current-step implementation. The separate browser extension supports Greenhouse, Lever, and Ashby; Workday and all live portal behavior still require your own testing. Nothing submits an application.

**Core Principle**: Nothing the system writes about you may go out unless it traces to a fact in your verified profile. This is enforced by **Truth Guard** and measured on a test set, not assumed.

## Architecture

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  Profile    │     │   Job       │     │  Evidence   │     │  Matching   │
│  (YAML)     │────▶│  Parser     │────▶│  Engine     │────▶│  & Ranking  │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
                           │                    │                    │
                           ▼                    ▼                    ▼
                    ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
                    │ Eligibility │     │  GitHub     │     │   Config    │
                    │   Check     │     │  Analysis   │     │  (weights)  │
                    └─────────────┘     └─────────────┘     └─────────────┘
                           │                    │                    │
                           └────────────────────┴────────────────────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │  Tailoring  │
                                         │  (LLM)      │
                                         └─────────────┘
                                                │
                                                ▼
                                         ┌─────────────┐
                                         │ Truth Guard │────▶ Claim Ledger (SQLite)
                                         │  (3 layers) │
                                         └─────────────┘
                                                │
                           ┌────────────────────┼────────────────────┐
                           ▼                    ▼                    ▼
                    ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
                    │   Resume    │     │   Cover     │     │   Form      │
                    │   Output    │     │   Letter    │     │   Answers   │
                    └─────────────┘     └─────────────┘     └─────────────┘
                           │                    │                    │
                           └────────────────────┼────────────────────┘
                                                ▼
                                         ┌─────────────┐
                                         │  Autofill   │──▶ Human Approval
                                         │  (Playwright)│
                                         └─────────────┘
```

### Pipeline Stages

1. **Profile Load** - Load and validate `profile.yaml` (Pydantic models)
2. **Job Parse** - Extract structured data from job description text
3. **Eligibility Check** - Rule-based: graduation year, degree, CGPA, internship vs full-time
4. **Evidence Engine** - Skill levels (Demonstrated/Claimed/Missing) + GitHub analysis + freshness
5. **Matching & Ranking** - Embedding similarity + exact match, weighted by evidence level
6. **Tailoring** - LLM generates bullets/cover letter from matched facts only
7. **Truth Guard** - 3-layer verification (Structure → Rules → Judge LLM)
8. **Claim Ledger** - SQLite audit trail for every sentence sent anywhere

### Data Flow

Every stage reads and writes JSON, so each can be tested independently. The profile is the single source of truth—only you edit it.

## Quick Start

### Prerequisites

- Python 3.11+
- GitHub token only if you choose to analyze repositories (use the narrowest read-only scope)
- LLM API key (OpenAI, Anthropic, or compatible)

### Installation

```bash
# Clone and enter
git clone <your-repo>
cd career-copilot

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# Install dependencies
pip install -e ".[dev]"

# Copy environment template and fill in your keys
cp .env.example .env
# Edit .env with your API keys

# Copy sample profile and customize
cp profile.sample.yaml profile.yaml
# Edit profile.yaml with YOUR verified facts
```

### Configuration

Key files:
- `config.yaml` - Model names, weights, freshness rules, paths
- `profile.yaml` - Your verified facts (NOT committed to git)
- `.env` - API keys and secrets (NOT committed to git)

### Running

```bash
# Parse a job description and get eligibility + match + tailored resume
career-copilot run --job-file data/jobs/example.txt

# Check whether the local labels can support a grouped ranking experiment
career-copilot eval --jobs-dir data/jobs --labels data/labels.yaml

# Compare a ranking against human relevance labels
career-copilot ranking-eval --labels data/labels.yaml --baseline-ranking data/ranking.json

# Run Truth Guard mutation tests
pytest tests/unit/test_guard.py tests/unit/test_mutate.py -v

# Track an application
career-copilot track add --job-id <id> --status applied --job-type internship --resume-version v1

# Read one official HTTPS RSS, Atom, or JSON feed URL that you provide (no job-page crawling)
career-copilot discover https://careers.example/jobs.xml

# Review application outcomes and build a fact-grounded interview plan
career-copilot analytics
career-copilot interview data/jobs/example.txt
```

`career-copilot interview-score --question "..." --answer "..." --fact-id proj.example.01`
checks a practice answer against the cited profile fact IDs through Truth Guard. It may use the
configured LLM judge. A missing or weak answer is reported as unverified/flagged, never silently
treated as truthful.

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`; install with
`python -m pip install -e ".[dev,eval]"`. For the browser extension, run
`cd ..\career-copilot-extension`, `npm ci`, and `npm test`, then load that folder's `dist`
directory as an unpacked extension in Chrome.

## Project Structure

```
career-copilot/
├── .env.example              # Placeholder environment template
├── config.yaml               # Model, matching, safety, and path settings
├── profile.sample.yaml       # Placeholder only; real profile is gitignored
├── pyproject.toml            # Package metadata, dependencies, and tool config
├── scripts/
│   ├── label_jobs.py         # Interactive job-labeling helper
│   └── setup_profile.py      # Interactive verified-profile setup
├── src/career_copilot/
│   ├── models/               # Pydantic profile, job, guard, and tracker models
│   ├── autofill/             # Safe field mapper, drift detection, ATS adapters
│   ├── analytics.py          # Application outcome summaries and CSV export
│   ├── discovery.py          # User-supplied official-feed reader
│   ├── interview.py          # Fact-cited interview preparation and scoring
│   ├── personalized_ranking.py
│   ├── ranking_evaluation.py
│   └── cli.py                # User-facing workflows
└── tests/
    ├── fixtures/             # Synthetic Workday markup
    ├── eval/                 # Offline readiness wrapper and metric helpers
    └── unit/                 # Synthetic unit and safety tests
```

## Evaluation & Benchmarks

No personalized quality metric is claimed until you provide and label a sufficiently varied job
dataset. Unit tests use synthetic examples only and are not product results.

### Personalized Ranking Status

The current production matcher remains the explainable embedding/exact-match baseline in
`src/career_copilot/match.py`. The offline learned ranker in `src/career_copilot/personalized_ranking.py`
is an experiment only: it does not replace the matcher, affect its explanations, decide eligibility,
or initiate or approve applications.

Use `python scripts/label_jobs.py` to add an overall job relevance label to each job: `0` (not
relevant), `1` (weak), `2` (good), or `3` (strong). Existing job labels are preserved; the script
prompts for any missing relevance, required/preferred skill evidence, or eligibility values. Label
required and preferred skill evidence separately (`demonstrated`, `claimed`, or `missing`); those
evidence annotations are ranker features, not substitutes for the independent job-preference
relevance rating. The older `_ranking` list is not used for training, splitting, or evaluation.

Run the supervised experiment after collecting at least **30 distinct job groups**, with at least
**10 distinct jobs in each binary relevance class** (relevance 0–1 and 2–3). Prefer **40–50 real,
varied job postings** with ratings across multiple values from 0 to 3; duplicate copies of the same
company, normalized title, and skill requirements are kept in one split group. The held-out fold
must contain at least two groups from each relevance class. Constant ratings, a heavily imbalanced
dataset, missing skill-evidence fields, or an unsuitable split are reported as insufficient; no
model or product metric is produced.

Install the existing evaluation extra for scikit-learn:

```bash
pip install -e ".[dev,eval]"
```

Create `data/baseline-ranking.json` as a JSON array of **all eligible labeled job IDs ordered by the
existing matcher** (highest current `match.score` first), e.g.:

```json
["job_alpha", "job_beta", "job_gamma"]
```

Then run:

```bash
career-copilot ranking-train --labels data/labels.yaml --baseline-ranking data/baseline-ranking.json --seed 42 --output data/ranking-evaluation.json
```

The command uses a deterministic, group-stratified 80/20 holdout. A standardized ridge regressor
is fitted only on the training fold using summaries of required/preferred skill evidence; scaling
statistics are also fit only on that fold. It ignores `_ranking`, relevance is only the prediction
target, and eligibility is excluded from model features. It compares the supplied current-matcher
order with learned predictions on the same held-out jobs using graded NDCG@10 and Precision@10
(relevance 2–3 is positive), and includes per-feature contributions and model parameters in the
optional JSON report. Reproducing the baseline order is an input step; training and metric
calculation make no network/API calls and do not read `.env` credentials.

The checked-in labels currently contain only four job records and all four have relevance `3`;
they are insufficient for training or meaningful evaluation. Tests use clearly synthetic,
in-memory labels only to verify split/training mechanics. Run them with
`pytest tests\unit\test_personalized_ranking.py tests\unit\test_label_jobs.py -q`; their scores
are not product results.
Single-user held-out metrics on real labels remain exploratory and are not proof of generalization
or job eligibility. Existing matching explanations and eligibility/application gates remain
unchanged.

### Dataset
- 40–50 real internship job descriptions (AI/ML & SDE)
- Labeled by you: required skills, your evidence level per skill, eligibility judgment, top-10 ranking

### Metrics to measure after supplying real labels

| Metric | How Measured | Status |
|--------|--------------|--------|
| Requirement extraction P/R | Parser vs. your labeled skills | Not measured |
| Eligibility accuracy | Rule output vs. your labels | Not measured |
| Evidence-level accuracy | System label vs. your label per skill | Not measured |
| Match ranking quality | System top-10 overlap with yours | Not measured |
| Truth Guard catch rate | Mutated bullets rejected/flagged per type | Synthetic tests only |
| Truth Guard false-block rate | Honest bullets wrongly rejected | Not measured on your data |
| Ledger completeness | Outgoing items with a full entry | Test coverage only |
| Consistency detection | Seeded contradictions found / total | Test coverage only |

### Running Evaluation

```bash
# Inspect local evaluation-data readiness (does not parse job text or call an API)
career-copilot eval --jobs-dir data/jobs --labels data/labels.yaml --output eval-readiness.json

# Train/evaluate the offline ranker only with sufficient labels and a current-matcher baseline
career-copilot ranking-train --labels data/labels.yaml --baseline-ranking data/ranking.json

# Truth Guard test sets (adversarial, honest, mutation)
pytest tests/unit/test_guard.py -v
pytest tests/unit/test_mutate.py -v
```

`career-copilot eval` reports dataset counts and whether the relevance labels support
a group-stratified ranking holdout. It does not compute product-quality metrics.
Requirement extraction, eligibility, Truth Guard, and outcome metrics remain
unmeasured until you supply and manually rate an adequate real-world evaluation set.

## Security & Privacy

- **Secrets**: API keys and GitHub token in `.env` (gitignored)
- **Personal data**: `profile.yaml`, ledger DB, screenshots, run logs stay local
- **Model data**: Job text + profile facts sent to LLM API; strip PII before sending
- **Portal terms**: Read each portal's terms; visible browser, human pace, your account only
- **No auto-submit**: Human approves every submission; attestations never automatic
- **Retention**: `career-copilot cleanup --older-than 30d` removes old screenshots/logs

## Development

### Code Quality

```bash
# Format
ruff format src tests

# Lint
ruff check src tests

# Type check
mypy src

# Test
pytest -v

# Pre-commit (install once: pre-commit install)
pre-commit run --all-files
```

### Adding a New Module

1. Define Pydantic models in `src/career_copilot/models/`
2. Implement module in `src/career_copilot/<module>.py`
3. Write unit tests in `tests/unit/test_<module>.py`
4. Add CLI command in `src/career_copilot/cli.py`
5. Run tests and type checks

## Current Coverage and Manual Gates

| Area | Current status |
|-------|-------|
| Python core | Profile validation, job parsing, eligibility, evidence/matching, tailoring, Truth Guard, SQLite ledger/tracker, gap analysis, defense pack, and evaluation scaffolding are implemented. |
| Official-source discovery | Reads one user-supplied HTTPS RSS/Atom/JSON feed only; it does not crawl postings or discover feeds automatically. |
| Autofill | Greenhouse, Lever, and Ashby adapters are fixture-oriented; Workday is best-effort for the visible step only. On 2026-12-23 the browser extension filled one live form each on Greenhouse, Lever and Ashby, with nothing submitted; field coverage and accuracy were not measured. The Python adapters have not been live-tested. |
| Interview and outcomes | CLI commands build an interview plan, check mock answers against explicitly cited facts, and summarize tracker outcomes. |
| Evaluation | The checked-in labels are insufficient for training or meaningful personalized metrics; generated test metrics are synthetic mechanics checks only. |

Before real use, you must write and verify your own `profile.yaml`, keep API keys and any GitHub
token in a local ignored `.env`, label varied real postings, review every generated claim, and
perform visible dry-run smoke tests on each ATS you intend to use. You must personally complete
CAPTCHAs, login challenges, consent/attestation and sensitive fields, review screenshots, and click
Submit. Workday compatibility, field accuracy, and unassisted completion remain unverified.

## Honest Limits

- **Not a startup**: Single-user, local-only, no hosting
- **No auto-submit**: You click Submit
- **No CAPTCHA bypass**: Tool fills ordinary fields, then waits for you to solve it and submit
- **No LinkedIn/Naukri/Internshala**: Terms restrict automation
- **Small or missing dataset**: the current labels do not support training or personalized metrics
- **Truth Guard**: Reduces false statements; does not guarantee correctness. You are accountable for what you submit.
- **Portal compatibility**: form structures change; test each public form manually and expect some fields or steps to require your input.

## License

MIT — but more importantly, this is a **portfolio project**. Describe it honestly: "I built a tool that tailors my résumé to a job description and refuses to write anything my verified profile does not support." Evidence: catch rate per mutation type, false-block rate, one failure you found and fixed.

---

*Built with Python 3.11+, Pydantic, sentence-transformers, Playwright, SQLite, a hosted LLM API, and a separate Chrome extension.*