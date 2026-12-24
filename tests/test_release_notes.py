"""Unit tests of tools/release_notes.py."""

import pytest

from tools import release_notes

CHANGELOG = """# Changelog

## Unreleased

## 1.1.0 - 2027-02-01

- More files.

Second paragraph.

## 1.0.0

- First release.

## 0.9.0
"""


def repository(tmp_path, version: str = "1.1.0"):
    (tmp_path / "luts.toml").write_text(f'version = "{version}"\n', encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8")
    return tmp_path


def test_changelog_section():
    assert release_notes.changelog_section(CHANGELOG, "1.1.0") == "- More files.\n\nSecond paragraph."
    assert release_notes.changelog_section(CHANGELOG, "1.0.0") == "- First release."


@pytest.mark.parametrize(
    ("version", "message"),
    [
        ("2.0.0", "has no section for 2.0.0"),
        ("1.0", "has no section for 1.0"),
        ("0.9.0", "section for 0.9.0 is empty"),
        ("Unreleased", "section for Unreleased is empty"),
    ],
)
def test_changelog_section_refuses(version, message):
    with pytest.raises(release_notes.ReleaseError, match=message):
        release_notes.changelog_section(CHANGELOG, version)


def test_release_notes(tmp_path):
    assert release_notes.release_notes(repository(tmp_path), "1.1.0").startswith("- More files.")


@pytest.mark.parametrize(
    ("version", "message"),
    [
        ("v1.1.0", "'v1.1.0' is not a MAJOR.MINOR.PATCH version"),
        ("1.1.0-beta.1", "is not a MAJOR.MINOR.PATCH version"),
        ("01.1.0", "is not a MAJOR.MINOR.PATCH version"),
        ("1.0.0", "luts.toml is at version 1.1.0, not 1.0.0"),
    ],
)
def test_release_notes_refuses(tmp_path, version, message):
    with pytest.raises(release_notes.ReleaseError, match=message):
        release_notes.release_notes(repository(tmp_path), version)


def test_main(tmp_path, capsys, monkeypatch):
    assert release_notes.main(["1.1.0"], repository(tmp_path)) == 0
    assert capsys.readouterr().out == "- More files.\n\nSecond paragraph.\n"
    assert release_notes.main(["1.0.0"], tmp_path) == 1
    assert capsys.readouterr().err == "release_notes: luts.toml is at version 1.1.0, not 1.0.0\n"
    assert release_notes.main([], tmp_path) == 1
    assert capsys.readouterr().err == "usage: release_notes.py VERSION\n"
    monkeypatch.setattr("sys.argv", ["release_notes.py", "9.9.9"])
    assert release_notes.main() == 1
    assert "luts.toml is at version" in capsys.readouterr().err
