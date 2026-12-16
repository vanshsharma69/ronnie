"""Create one GitHub issue per open task in TASKS.md, with labels.

Needs the GitHub CLI, signed in: `winget install GitHub.cli`, then `gh auth login`.

    python scripts/create_issues.py --dry-run   # show what would be created
    python scripts/create_issues.py             # create the issues

Issues are titled "[area] Title". A task whose title already exists as an issue, open or
closed, with or without the "[area]" prefix, is skipped, so it is safe to run again.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

TASK = re.compile(r"^(\d+)\. (🟢|🟡|🔴) \*\*\[([\w-]+)\] (.+?)\*\*\s*(.*)$")
LEVEL = {"🟢": "good first issue", "🟡": "medium", "🔴": "hard"}
COLORS = {"good first issue": "7057ff", "medium": "fbca04", "hard": "d93f0b"}


def gh(*args):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, encoding="utf-8").stdout


def tasks(path):
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        match = TASK.match(line.strip())
        if match:
            number, level, area, title, details = match.groups()
            yield number, LEVEL[level], area, title.rstrip("."), details


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    dry = "--dry-run" in sys.argv
    found = list(tasks(Path(__file__).resolve().parent.parent / "TASKS.md"))
    existing = set()
    if not dry:
        issues = json.loads(gh("issue", "list", "--state", "all", "--limit", "500", "--json", "title"))
        existing = {re.sub(r"^\[[\w-]+\] ", "", i["title"]).rstrip(".") for i in issues}
        labels = {label for _, level, area, _, _ in found for label in (level, area, "help wanted")}
        for label in sorted(labels):
            gh("label", "create", label, "--force", "--color", COLORS.get(label, "c5def5"))
    for number, level, area, title, details in found:
        if title in existing:
            print(f"skip   #{number} {title}")
            continue
        body = (
            f"{details}\n\n"
            f"Task {number} in [TASKS.md](../blob/main/TASKS.md). Difficulty: **{level}**.\n\n"
            "Comment here to say you're working on it, then follow "
            "[CONTRIBUTING.md](../blob/main/CONTRIBUTING.md) to set up and open a PR."
        )
        if dry:
            print(f"create #{number} [{level}, {area}] {title}")
            continue
        labels = ",".join([level, area, "help wanted"])
        gh("issue", "create", "--title", f"[{area}] {title}", "--body", body, "--label", labels)
        print(f"made   #{number} {title}")


if __name__ == "__main__":
    main()
