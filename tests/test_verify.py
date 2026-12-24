"""Tests of verify.py.

The ``built`` fixture runs the real OpenColorIO baker on 5-point cubes, as in
test_build.py: the rebuild check is a comparison with a real bake.
"""

import shutil

import pytest

import build
import verify
from tests.test_build import PLAN_TEXT, built  # noqa: F401  (built is a fixture)

CUBE = "aces-2.1/apple-log/apple-log_to_rec709_aces2-sdr-100nit-rec709_5.cube"
CLF = "aces-2.1/apple-log/apple-log_to_rec709_aces2-sdr-100nit-rec709_5.clf"


@pytest.fixture
def copy(built, tmp_path):  # noqa: F811
    """A copy of the small build that a test may damage."""
    root = tmp_path / "copy"
    shutil.copytree(built, root)
    return root


def errors(capsys) -> list[str]:
    return capsys.readouterr().err.splitlines()


def test_a_fresh_build_passes_every_check(built, capsys):  # noqa: F811
    assert verify.main([], root=built) == 0
    assert capsys.readouterr().out == "10 files checked\n"
    assert verify.main(["--rebuild"], root=built) == 0
    assert capsys.readouterr().out == "10 files checked and rebuilt\n"
    assert verify.main(["--input", "arri-logc4", "--rebuild"], root=built) == 0
    assert capsys.readouterr().out == "5 files checked and rebuilt\n"


def test_a_missing_file_is_reported(copy, capsys):
    (copy / CUBE).unlink()
    assert verify.main(["--rebuild"], root=copy) == 1
    assert errors(capsys) == [
        f"verify.py: {CUBE}: missing",
        f"verify.py: {CUBE}: missing",
        "verify.py: 2 problems",
    ]


def test_a_changed_length_is_reported(copy, capsys):
    with (copy / CUBE).open("ab") as file:
        file.write(b"\n")
    assert verify.main([], root=copy) == 1
    lines = errors(capsys)
    assert lines[0].startswith(f"verify.py: {CUBE}: ") and lines[0].endswith(" bytes, the index says " + str(len((copy / CUBE).read_bytes()) - 1))
    assert lines[1:] == ["verify.py: 1 problems"]


def test_a_changed_byte_is_reported(copy, capsys):
    data = (copy / CUBE).read_bytes()
    (copy / CUBE).write_bytes(data.replace(b"Input: Apple Log", b"Input: Apple Lag"))
    assert verify.main([], root=copy) == 1
    assert errors(capsys) == [
        f"verify.py: {CUBE}: SHA-256 differs from the index",
        "verify.py: 1 problems",
    ]


def test_an_unlisted_lut_file_is_reported_and_other_files_are_not(copy, capsys):
    (copy / "aces-2.1/apple-log/extra_5.cube").write_text("LUT_3D_SIZE 5\n")
    (copy / "aces-2.1/apple-log/notes.txt").write_text("not a LUT\n")
    assert verify.main([], root=copy) == 1
    assert errors(capsys) == [
        "verify.py: aces-2.1/apple-log/extra_5.cube: not in the folder's index.json",
        "verify.py: 1 problems",
    ]


def test_a_folder_readme_must_be_what_build_writes(copy, capsys):
    readme = copy / "aces-2.1/apple-log/README.md"
    readme.write_text(readme.read_text("utf-8") + "edited by hand\n", encoding="utf-8")
    (copy / "aces-2.1/arri-logc4/README.md").unlink()
    assert verify.main([], root=copy) == 1
    assert errors(capsys) == [
        "verify.py: aces-2.1/apple-log/README.md: differs from what build.py writes",
        "verify.py: aces-2.1/arri-logc4/README.md: missing",
        "verify.py: 2 problems",
    ]


def test_root_indexes_are_checked_only_for_a_whole_check(copy, capsys):
    (copy / "SHA256SUMS").unlink()
    with (copy / "index.md").open("a") as file:
        file.write("edited by hand\n")
    assert verify.main(["--input", "apple-log"], root=copy) == 0
    capsys.readouterr()
    assert verify.main([], root=copy) == 1
    assert errors(capsys) == [
        "verify.py: index.md: differs from what build.py --index writes",
        "verify.py: SHA256SUMS: missing",
        "verify.py: 2 problems",
    ]


def test_plan_errors_are_reported(copy, capsys):
    assert verify.main(["--input", "nope"], root=copy) == 1
    assert errors(capsys) == ["verify.py: luts.toml has no input named 'nope'"]
    (copy / "aces-2.1/arri-logc4/index.json").unlink()
    assert verify.main([], root=copy) == 1
    assert "aces-2.1/arri-logc4/index.json is missing" in errors(capsys)[0]


@pytest.mark.parametrize(
    ("committed", "fresh", "expected"),
    [
        ("LUT_3D_SIZE 2\n0.5 0.25 1\n", "LUT_3D_SIZE 2\n0.5 0.25 1\n", 0.0),
        ("LUT_3D_SIZE 2\n0.5 0.25 1\n", "LUT_3D_SIZE 2\n0.5 0.26 1\n", 0.01),
        ("0.5 -1e-3\n", "0.5 1e-3\n", 0.002),
        ("TITLE \"a\"\n", "TITLE \"a\"\n", 0.0),
        ("TITLE \"a\"\n0.5\n", "TITLE \"b\"\n0.5\n", None),
        ("0.5 0.5\n", "0.5\n", None),
        ("# OpenColorIO: v2.6\n0.5\n", "# OpenColorIO: v2.7\n0.5\n", None),
        ("LUT_3D_SIZE 33\n", "LUT_1D_SIZE 33\n", None),
    ],
)
def test_largest_difference(committed, fresh, expected):
    result = verify.largest_difference(committed, fresh)
    assert result == (None if expected is None else pytest.approx(expected))


def test_rebuild_is_exact_unless_a_tolerance_is_given(copy, capsys):
    text = (copy / CUBE).read_text("ascii")
    line = text.splitlines()[-1]
    first = line.split(" ")[0]
    moved = f"{float(first) + 0.001:.6f}"
    (copy / CUBE).write_text(text[: -len(line) - 1] + line.replace(first, moved, 1) + "\n")
    assert verify.main(["--input", "apple-log", "--rebuild"], root=copy) == 1
    assert f"verify.py: {CUBE}: a fresh bake gives different bytes" in errors(capsys)
    assert verify.main(["--input", "apple-log", "--rebuild", "--tolerance", "0.0001"], root=copy) == 1
    assert any(
        line.startswith(f"verify.py: {CUBE}: a fresh bake differs by 0.001") and "over 0.0001" in line
        for line in errors(capsys)
    )
    plan = build.parse_plan(PLAN_TEXT)
    config = build.load_config(plan)
    assert verify.check_rebuild(plan, config, copy, plan.inputs[0], 0.002) == []


def test_rebuild_refuses_other_text_even_with_a_tolerance(copy):
    text = (copy / CLF).read_text("utf-8")
    (copy / CLF).write_text(text.replace("Apple Log to", "Apple Lag to"), encoding="utf-8")
    plan = build.parse_plan(PLAN_TEXT)
    config = build.load_config(plan)
    assert verify.check_rebuild(plan, config, copy, plan.inputs[0], 0.5) == [
        f"{CLF}: a fresh bake differs in more than its numbers"
    ]
