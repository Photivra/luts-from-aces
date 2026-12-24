"""Check that a version is ready to release, and print its changelog entry.

``.github/workflows/release.yml`` runs this before it tags anything. A version
is ready when it is the ``version`` of ``luts.toml`` and ``CHANGELOG.md`` has a
``## <version>`` section with text in it.

Usage::

    python tools/release_notes.py 1.0.0     # prints the section; exit 1 when not ready
"""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

#: MAJOR.MINOR.PATCH, as https://semver.org section 2 writes a release version.
VERSION = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")


class ReleaseError(Exception):
    """The version is not ready to release."""


def changelog_section(changelog: str, version: str) -> str:
    """Return the text under the ``## <version>`` heading of the changelog.

    A date after the version, as in ``## 1.0.0 - 2027-01-05``, is allowed.

    :raises ReleaseError: when there is no such heading, or nothing under it.
    """
    lines = changelog.splitlines()
    heading = re.compile(rf"## {re.escape(version)}( .*)?")
    starts = [number for number, line in enumerate(lines) if heading.fullmatch(line)]
    if not starts:
        raise ReleaseError(f"CHANGELOG.md has no section for {version}")
    body = []
    for line in lines[starts[0] + 1 :]:
        if line.startswith("## "):
            break
        body.append(line)
    text = "\n".join(body).strip()
    if not text:
        raise ReleaseError(f"CHANGELOG.md's section for {version} is empty")
    return text


def release_notes(root: Path, version: str) -> str:
    """Return the release notes of ``version``.

    :raises ReleaseError: when the version is not MAJOR.MINOR.PATCH, is not the
        version of ``luts.toml``, or has no changelog section.
    """
    if not VERSION.fullmatch(version):
        raise ReleaseError(f"{version!r} is not a MAJOR.MINOR.PATCH version")
    planned = tomllib.loads((root / "luts.toml").read_text(encoding="utf-8"))["version"]
    if planned != version:
        raise ReleaseError(f"luts.toml is at version {planned}, not {version}")
    return changelog_section((root / "CHANGELOG.md").read_text(encoding="utf-8"), version)


def main(arguments: list[str] | None = None, root: Path | None = None) -> int:
    """Print the release notes of the version given on the command line.

    :returns: 0 when the version is ready, 1 otherwise, with the reason printed.
    """
    arguments = sys.argv[1:] if arguments is None else arguments
    root = root or Path(__file__).resolve().parent.parent
    if len(arguments) != 1:
        print("usage: release_notes.py VERSION", file=sys.stderr)
        return 1
    try:
        print(release_notes(root, arguments[0]))
    except ReleaseError as error:
        print(f"release_notes: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
