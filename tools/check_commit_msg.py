#!/usr/bin/env python3
"""Check commit messages follow Conventional Commits."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

TYPES = (
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
)
SUBJECT = re.compile(rf"^(?:{'|'.join(TYPES)})(?:\([A-Za-z0-9][A-Za-z0-9._/-]*\))?!?: \S.*$")
MAX_SUBJECT_LENGTH = 72


def subject_of(message: str) -> str:
    for line in message.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            return stripped
    return ""


def message_errors(message: str) -> list[str]:
    subject = subject_of(message)
    if not subject:
        return ["commit message is empty"]
    if subject.startswith("Merge "):
        return []
    errors: list[str] = []
    if not SUBJECT.match(subject):
        errors.append(
            "subject does not follow Conventional Commits "
            "(<type>(<scope>)!: <description>); "
            f"allowed types: {', '.join(TYPES)}"
        )
    if len(subject) > MAX_SUBJECT_LENGTH:
        errors.append(f"subject is {len(subject)} characters; the limit is {MAX_SUBJECT_LENGTH}")
    if subject.endswith("."):
        errors.append("subject must not end with a period")
    return errors


def check_text(text: str, label: str) -> bool:
    errors = message_errors(text)
    for error in errors:
        print(f"{label}: {error}", file=sys.stderr)
    return not errors


def check_range(rev_range: str) -> bool:
    try:
        result = subprocess.run(
            ["git", "rev-list", "--reverse", rev_range],
            text=True,
            capture_output=True,
            check=False,
        )
    except OSError as error:
        print(f"cannot run git: {error}", file=sys.stderr)
        return False
    if result.returncode != 0:
        print(f"cannot resolve range {rev_range!r}: {result.stderr.strip()}", file=sys.stderr)
        return False
    commits = result.stdout.splitlines()
    ok = True
    for commit in commits:
        message = subprocess.run(
            ["git", "log", "-1", "--format=%B", commit],
            text=True,
            capture_output=True,
            check=True,
        ).stdout
        ok = check_text(message, commit[:12]) and ok
    if ok:
        print(f"{len(commits)} commit message(s) checked")
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", type=Path, help="commit message file passed by git")
    parser.add_argument("--range", dest="rev_range", help="git revision range to check")
    args = parser.parse_args()
    if args.rev_range and args.file:
        parser.error("choose either a message file or --range, not both")
    if args.rev_range:
        return 0 if check_range(args.rev_range) else 1
    if args.file:
        return 0 if check_text(args.file.read_text(encoding="utf-8"), str(args.file)) else 1
    parser.error("a commit message file or --range is required")


if __name__ == "__main__":
    raise SystemExit(main())
