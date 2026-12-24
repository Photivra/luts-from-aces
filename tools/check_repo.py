"""Repository checks that run on every pull request.

Each check reads tracked text files and reports problems as plain strings, so
the checks can be unit tested without a repository.

Checks:

* every relative link in ``llms.txt`` points at a file that exists;
* no file names a host that contains ``staging`` (private test deployments are
  never named in this public repository);
* no file holds a home-directory path or an e-mail address (no personal data).
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

#: A Markdown link target, as in ``[text](target)``.
LINK = re.compile(r"\]\(([^)\s]+)\)")

#: A host name with "staging" in one of its labels.
PRIVATE_HOST = re.compile(r"\b[\w.-]*staging[\w-]*\.[a-z][\w.-]*\b", re.IGNORECASE)

#: A path inside a person's home folder on macOS, Linux or Windows.
HOME_PATH = re.compile(r"(/Users/|/home/|[A-Za-z]:\\Users\\)[A-Za-z0-9._-]+")

#: An e-mail address.
EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b")

#: Addresses that are not personal: the ones commit trailers and GitHub use.
ALLOWED_EMAILS = frozenset({"noreply@anthropic.com", "git@github.com"})

#: Files whose content is generated data, never prose: LUT files and lock files.
SKIPPED_SUFFIXES = (".cube", ".clf")
SKIPPED_NAMES = frozenset({"requirements.txt", "requirements-dev.txt", "SHA256SUMS"})


def broken_links(llms_text: str, existing: set[str]) -> list[str]:
    """Return a problem for each relative link in ``llms.txt`` with no file.

    :param llms_text: the content of ``llms.txt``.
    :param existing: the repository's tracked paths, relative to its root.
    """
    problems = []
    for target in LINK.findall(llms_text):
        if "://" in target or target.startswith("#"):
            continue
        path = target.split("#", 1)[0]
        if path not in existing:
            problems.append(f"llms.txt links to a missing file: {path}")
    return problems


def text_problems(path: str, text: str) -> list[str]:
    """Return the problems found in one file's text.

    :param path: the file's path, used in the messages.
    :param text: the file's content.
    """
    problems = []
    for number, line in enumerate(text.splitlines(), start=1):
        if PRIVATE_HOST.search(line):
            problems.append(f"{path}:{number}: names a host that contains 'staging'")
        if HOME_PATH.search(line):
            problems.append(f"{path}:{number}: holds a home-directory path")
        for match in EMAIL.finditer(line):
            if match.group(0).lower() not in ALLOWED_EMAILS:
                problems.append(f"{path}:{number}: holds an e-mail address")
    return problems


def is_checked(path: str) -> bool:
    """Say whether a tracked file is prose or code that the text checks read."""
    name = path.rsplit("/", 1)[-1]
    return name not in SKIPPED_NAMES and not path.endswith(SKIPPED_SUFFIXES)


def check(root: Path, tracked: list[str]) -> list[str]:
    """Run every check and return all problems.

    :param root: the repository's root folder.
    :param tracked: the tracked paths, relative to ``root``.
    """
    problems = []
    existing = set(tracked)
    if "llms.txt" in existing:
        problems += broken_links((root / "llms.txt").read_text(encoding="utf-8"), existing)
    for path in tracked:
        if not is_checked(path):
            continue
        try:
            text = (root / path).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        problems += text_problems(path, text)
    return problems


def tracked_files(root: Path) -> list[str]:
    """Return the paths git tracks under ``root``."""
    result = subprocess.run(
        ["git", "ls-files"], cwd=root, check=True, capture_output=True, text=True
    )
    return result.stdout.splitlines()


def main(root: Path | None = None) -> int:
    """Run the checks on the repository and print the problems.

    :returns: 0 when there are none, 1 otherwise.
    """
    root = root or Path(__file__).resolve().parent.parent
    problems = check(root, tracked_files(root))
    for problem in problems:
        print(problem)
    print(f"check_repo: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
