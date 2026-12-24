"""Say whether PyPI has a newer OpenColorIO release than the pinned one.

A newer OpenColorIO is how a newer ACES config arrives: the configs are built
into the library. ``.github/workflows/upstream.yml`` runs this weekly and opens
an issue when there is one.

Usage::

    python tools/check_upstream.py     # exit 0: up to date; 10: newer release; 1: error
"""

from __future__ import annotations

import json
import re
import sys
import urllib.request
from pathlib import Path

#: Where PyPI describes the package (https://docs.pypi.org/api/json/).
PYPI_URL = "https://pypi.org/pypi/opencolorio/json"

#: The exit code that means "a newer release exists".
NEWER = 10

#: A final release: numbers and dots only, so no alpha, beta or release candidate.
FINAL = re.compile(r"\d+(\.\d+)*")

#: The line of ``requirements.in`` that pins OpenColorIO.
PIN = re.compile(r"(?m)^opencolorio==(\S+)$")


class UpstreamError(Exception):
    """The check could not be made."""


def pinned_version(requirements: str) -> str:
    """Return the OpenColorIO version that ``requirements.in`` pins.

    :raises UpstreamError: when the file has no ``opencolorio==`` line.
    """
    match = PIN.search(requirements)
    if match is None:
        raise UpstreamError("requirements.in does not pin opencolorio")
    return match.group(1)


def version_key(version: str) -> tuple[int, ...]:
    """Return a final release's numbers, for comparing: ``"2.10.1"`` is ``(2, 10, 1)``."""
    return tuple(int(part) for part in version.split("."))


def newest_release(document: dict) -> str:
    """Return the newest final release that PyPI's JSON document lists with files.

    :raises UpstreamError: when the document lists none.
    """
    versions = [
        version
        for version, files in document.get("releases", {}).items()
        if FINAL.fullmatch(version) and any(not file.get("yanked") for file in files)
    ]
    if not versions:
        raise UpstreamError("PyPI lists no final release of opencolorio")
    return max(versions, key=version_key)


def fetch(url: str = PYPI_URL) -> dict:  # pragma: no cover - needs the network
    """Download and parse PyPI's JSON document for the package."""
    with urllib.request.urlopen(url, timeout=30) as response:  # noqa: S310 - fixed https URL
        return json.load(response)


def main(root: Path | None = None, fetch_document=fetch) -> int:
    """Compare the pin with PyPI and print the result.

    :param root: the repository's folder.
    :param fetch_document: returns PyPI's JSON document; a test passes a fake.
    :returns: 0 when the pin is the newest release, 10 when PyPI has a newer
        one, 1 when the check could not be made.
    """
    root = root or Path(__file__).resolve().parent.parent
    try:
        pinned = pinned_version((root / "requirements.in").read_text(encoding="utf-8"))
        newest = newest_release(fetch_document())
    except (UpstreamError, OSError, ValueError) as error:
        print(f"check_upstream: {error}", file=sys.stderr)
        return 1
    if version_key(newest) > version_key(pinned):
        print(f"OpenColorIO {newest} is newer than the pinned {pinned}")
        return NEWER
    print(f"OpenColorIO {pinned} is the newest release")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
