"""Unit tests of tools/check_repo.py."""

import subprocess
from pathlib import Path

from tools import check_repo

# Built from parts so that this file passes the checks it tests.
HOME = "/Us" + "ers/"
MAIL = "someone" + "@" + "example.org"
STAGING = "app.stag" + "ing.example.org"


def test_broken_links_reports_only_missing_relative_targets():
    text = "- [A](README.md)\n- [B](docs/missing.md#part)\n- [C](https://example.org/x)\n- [D](#top)\n"
    assert check_repo.broken_links(text, {"README.md"}) == [
        "llms.txt links to a missing file: docs/missing.md"
    ]


def test_text_problems_finds_each_kind_with_its_line():
    text = f"fine\nsee {STAGING}\nopen {HOME}name/file\nwrite {MAIL}\n"
    assert check_repo.text_problems("a.md", text) == [
        "a.md:2: names a host that contains 'staging'",
        "a.md:3: holds a home-directory path",
        "a.md:4: holds an e-mail address",
    ]


def test_text_problems_allows_the_addresses_tools_write():
    assert check_repo.text_problems("a.md", "Co-Authored-By: X <noreply@anthropic.com>") == []


def test_is_checked_skips_generated_data():
    assert check_repo.is_checked("README.md")
    assert not check_repo.is_checked("aces-2.1/apple-log/a_to_b_33.cube")
    assert not check_repo.is_checked("requirements.txt")


def test_check_reads_tracked_files_and_llms(tmp_path):
    (tmp_path / "llms.txt").write_text("[gone](gone.md)\n", encoding="utf-8")
    (tmp_path / "a.md").write_text(f"{HOME}name\n", encoding="utf-8")
    (tmp_path / "b.cube").write_text(f"{HOME}name\n", encoding="utf-8")
    (tmp_path / "c.bin").write_bytes(b"\xff\xfe\x00")
    problems = check_repo.check(tmp_path, ["llms.txt", "a.md", "b.cube", "c.bin"])
    assert problems == [
        "llms.txt links to a missing file: gone.md",
        "a.md:1: holds a home-directory path",
    ]


def test_check_without_llms(tmp_path):
    (tmp_path / "a.md").write_text("fine\n", encoding="utf-8")
    assert check_repo.check(tmp_path, ["a.md"]) == []


def _repository(tmp_path: Path, content: str) -> Path:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "a.md").write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "a.md"], cwd=tmp_path, check=True)
    return tmp_path


def test_main_passes_on_a_clean_repository(tmp_path, capsys):
    assert check_repo.main(_repository(tmp_path, "fine\n")) == 0
    assert capsys.readouterr().out == "check_repo: 0 problem(s)\n"


def test_main_fails_and_prints_problems(tmp_path, capsys):
    assert check_repo.main(_repository(tmp_path, f"{MAIL}\n")) == 1
    assert capsys.readouterr().out == (
        "a.md:1: holds an e-mail address\ncheck_repo: 1 problem(s)\n"
    )


def test_main_defaults_to_this_repository(monkeypatch):
    seen = {}

    def fake_tracked(root):
        seen["root"] = root
        return []

    monkeypatch.setattr(check_repo, "tracked_files", fake_tracked)
    assert check_repo.main() == 0
    assert (seen["root"] / "tools" / "check_repo.py").is_file()
