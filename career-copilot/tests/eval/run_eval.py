#!/usr/bin/env python3
"""Run the offline evaluation-data readiness check; this does not compute quality metrics."""

import argparse
import sys
from pathlib import Path

from typer.testing import CliRunner

from career_copilot.cli import app


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs-dir", type=Path, default=Path("data/jobs"))
    parser.add_argument("--labels", type=Path, default=Path("data/labels.yaml"))
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    cli_args = [
        "eval",
        "--jobs-dir",
        str(args.jobs_dir),
        "--labels",
        str(args.labels),
    ]
    if args.output:
        cli_args.extend(["--output", str(args.output)])

    result = CliRunner().invoke(app, cli_args)
    sys.stdout.write(result.output)
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
