"""Tests of build.py.

Most are unit tests of pure functions. The ones that take the ``built`` fixture
run the real OpenColorIO baker on 5-point cubes: only a real bake can show that
the calls to OpenColorIO work and that OpenColorIO reads the files back.
"""

import hashlib
import json
import tomllib
from pathlib import Path

import numpy
import pytest
import PyOpenColorIO as ocio

import build

PLAN_TEXT = """
version = "9.8.7"
config = "studio-config-v5.0.0_aces-v2.1_ocio-v2.6"
folder = "aces-2.1"

[[variants]]
format = "cube"
size = 5

[[variants]]
format = "clf"
size = 5

[sampling]
count = 400
seed = 3
stops_under = 4.0
stops_over = 2.0

[limits.tone-mapped]
5 = 400.0

[limits.loose]
5 = 500.0
direct = 1.0

[[inputs]]
name = "apple-log"
colorspace = "Apple Log"

[[inputs]]
name = "arri-logc4"
colorspace = "ARRI LogC4"

[[outputs]]
display_name = "rec709"
view_name = "aces2-sdr-100nit-rec709"
display = "Rec.1886 Rec.709 - Display"
view = "ACES 2.0 - SDR 100 nits (Rec.709)"

[[outputs]]
display_name = "srgb"
view_name = "untonemapped"
display = "sRGB - Display"
view = "Un-tone-mapped"
limits = "loose"

[[outputs]]
display_name = "g22-rec709"
view_name = "video-colorimetric"
display = "Gamma 2.2 Rec.709 - Display"
view = "Video (colorimetric)"
limits = "loose"
direct = true
"""


@pytest.fixture(scope="module")
def plan():
    return build.parse_plan(PLAN_TEXT)


@pytest.fixture(scope="module")
def config(plan):
    return build.load_config(plan)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A full build of the small plan, shared by the tests that only read it."""
    root = tmp_path_factory.mktemp("built")
    (root / "luts.toml").write_text(PLAN_TEXT, encoding="utf-8")
    assert build.main([], root=root) == 0
    return root


def changed(old: str, new: str) -> str:
    assert old in PLAN_TEXT
    return PLAN_TEXT.replace(old, new)


# --- luts.toml ---------------------------------------------------------------


def test_parse_plan_reads_everything(plan):
    assert plan.version == "9.8.7"
    assert plan.config == "studio-config-v5.0.0_aces-v2.1_ocio-v2.6"
    assert plan.folder == "aces-2.1"
    assert plan.inputs == (
        build.Input("apple-log", "Apple Log"),
        build.Input("arri-logc4", "ARRI LogC4"),
    )
    assert plan.outputs[1] == build.Output(
        "srgb", "untonemapped", "sRGB - Display", "Un-tone-mapped", "loose"
    )
    assert plan.variants == (build.Variant("cube", 5), build.Variant("clf", 5))
    assert plan.sampling == build.Sampling(400, 3, 4.0, 2.0)
    assert plan.outputs[0].limits == "tone-mapped"
    assert plan.outputs[2] == build.Output(
        "g22-rec709",
        "video-colorimetric",
        "Gamma 2.2 Rec.709 - Display",
        "Video (colorimetric)",
        "loose",
        True,
    )
    assert plan.mean_limits == {"tone-mapped": {5: 400.0}, "loose": {5: 500.0, "direct": 1.0}}
    assert build.variants_of(plan, plan.outputs[0]) == plan.variants
    assert build.variants_of(plan, plan.outputs[2]) == (build.Variant("clf", None),)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('version = "9.8.7"\n', "", "missing key 'version'"),
        ('name = "apple-log"', 'name = "Apple_Log"', "input name 'Apple_Log' is not a short name"),
        ('name = "apple-log"', "name = 3", "input name 3 is not a short name"),
        ('display_name = "srgb"', 'display_name = "../x"', "display name '../x' is not a short name"),
        ('view_name = "untonemapped"', 'view_name = ""', "view name '' is not a short name"),
        ('folder = "aces-2.1"', 'folder = "../aces"', "folder '../aces' is not a folder name"),
        ('folder = "aces-2.1"', "folder = 2", "folder 2 is not a folder name"),
        ('name = "arri-logc4"', 'name = "apple-log"', "input name 'apple-log' appears twice"),
        (
            'display_name = "srgb"\nview_name = "untonemapped"',
            'display_name = "rec709"\nview_name = "aces2-sdr-100nit-rec709"',
            "output 'rec709_aces2-sdr-100nit-rec709' appears twice",
        ),
        ('format = "clf"', 'format = "cube"', "variant 'cube 5' appears twice"),
        ('format = "clf"', 'format = "spi1d"', "unknown format 'spi1d'"),
        ('format = "clf"\nsize = 5', 'format = "clf"\nsize = 1', "size 1 is not a whole number from 2"),
        ('format = "clf"\nsize = 5', 'format = "clf"\nsize = 2.5', "size 2.5 is not a whole number from 2"),
        ('format = "clf"\nsize = 5', 'format = "clf"\nsize = 7', "no tone-mapped mean error limit for size 7"),
        ('limits = "loose"\n\n', 'limits = "none"\n\n', "no group of limits named 'none'"),
        ("direct = 1.0\n", "", "no loose mean error limit for size direct"),
        ("[sampling]", "[sampling", "luts.toml: "),
    ],
)
def test_parse_plan_refuses(old, new, message):
    with pytest.raises(build.BuildError, match="luts.toml: ") as raised:
        build.parse_plan(changed(old, new))
    assert message in str(raised.value)


def test_the_repository_plan_is_valid_and_complete():
    plan = build.parse_plan((build.ROOT / "luts.toml").read_text(encoding="utf-8"))
    config = build.load_config(plan)
    build.check_plan_against_config(plan, config)
    logs = [
        space.getName()
        for space in config.getColorSpaces()
        if space.getEncoding() == "log" and space.getFamily().startswith("Input")
    ]
    assert [source.colorspace for source in plan.inputs] == logs
    pairs = [
        (display, view)
        for display in config.getDisplays()
        for view in config.getViews(display)
        if view != "Raw"
    ]
    baked = [(output.display, output.view) for output in plan.outputs]
    held = [(item["display"], item["view"]) for item in held_outputs()]
    assert sorted(baked + held) == sorted(pairs)
    assert [pair for pair in pairs if pair in baked] == baked


def held_outputs() -> list[dict]:
    """The outputs luts.toml lists but does not bake."""
    return tomllib.loads((build.ROOT / "luts.toml").read_text(encoding="utf-8"))["held_outputs"]


# --- names and headers ---------------------------------------------------------


def test_file_name(plan):
    assert (
        build.file_name(plan.inputs[0], plan.outputs[0], plan.variants[0])
        == "apple-log_to_rec709_aces2-sdr-100nit-rec709_5.cube"
    )
    assert (
        build.file_name(plan.inputs[1], plan.outputs[1], plan.variants[1])
        == "arri-logc4_to_srgb_untonemapped_5.clf"
    )
    assert (
        build.file_name(plan.inputs[0], plan.outputs[2], build.DIRECT)
        == "apple-log_to_g22-rec709_video-colorimetric.clf"
    )


def test_cube_header_is_exact(plan):
    assert build.cube_header(plan, plan.inputs[0], plan.outputs[0]) == (
        'TITLE "Apple Log to Rec.1886 Rec.709 - Display, ACES 2.0 - SDR 100 nits (Rec.709)"\n'
        "# Input: Apple Log\n"
        "# Display: Rec.1886 Rec.709 - Display\n"
        "# View: ACES 2.0 - SDR 100 nits (Rec.709)\n"
        "# Config: studio-config-v5.0.0_aces-v2.1_ocio-v2.6\n"
        f"# OpenColorIO: {ocio.__version__}\n"
        "# Library: luts-from-aces 9.8.7\n"
        "# Not an official ACES or Academy product. A baked approximation. "
        "Licence and notices: https://github.com/Photivra/luts-from-aces\n"
    )


@pytest.mark.parametrize(
    ("colorspace", "message"),
    [
        ('Apple "Log"', "title holds a double quote"),
        ("Apple Lög", "not printable ASCII"),
        ("Apple\tLog", "not printable ASCII"),
        ("A" * 260, "over 250 bytes"),
    ],
)
def test_cube_header_refuses(plan, colorspace, message):
    with pytest.raises(build.BuildError, match=message):
        build.cube_header(plan, build.Input("x", colorspace), plan.outputs[0])


# --- the config ------------------------------------------------------------------


def test_load_config_refuses_an_unknown_config(plan):
    other = build.parse_plan(changed("studio-config-v5.0.0_aces-v2.1_ocio-v2.6", "no-such-config"))
    with pytest.raises(build.BuildError, match="has no built-in config 'no-such-config'"):
        build.load_config(other)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ('"Apple Log"', '"Apple Log 9"', "config has no color space 'Apple Log 9'"),
        ('"sRGB - Display"', '"sRGB"', "config has no display 'sRGB'"),
        ('"Un-tone-mapped"', '"Untone"', "config has no view 'Untone' on display 'sRGB - Display'"),
    ],
)
def test_check_plan_against_config_refuses(config, old, new, message):
    with pytest.raises(build.BuildError, match=message):
        build.check_plan_against_config(build.parse_plan(changed(old, new)), config)


# --- measuring -------------------------------------------------------------------


def test_sample_colors_are_repeatable_and_in_range(plan, config):
    first = build.sample_colors(config, plan, plan.inputs[0])
    second = build.sample_colors(config, plan, plan.inputs[0])
    assert first.shape == (400, 3)
    assert first.dtype == numpy.float32
    assert numpy.array_equal(first, second)
    assert first.min() >= 0.0 and first.max() <= 1.0
    assert not numpy.array_equal(first, build.sample_colors(config, plan, plan.inputs[1]))


def test_error_statistics():
    expected = numpy.zeros((100, 3), dtype=numpy.float32)
    measured = expected.copy()
    measured[0, 0] = 1.0
    measured[1] = (0.0, 5.0 / 1023.0, 0.0)
    measured[2] = (11.0 / 1023.0, 0.0, 5.0 / 1023.0)
    statistics = build.error_statistics(measured, expected)
    assert statistics == {"mean": 3.48, "p99": 21.12, "max": 1023.0, "over4": 3.0, "over10": 2.0}


def test_a_baked_file_reads_back_close_to_the_live_transform(plan, config, built):
    source, output = plan.inputs[0], plan.outputs[0]
    samples = build.sample_colors(config, plan, source)
    expected = build.reference(config, source, output, samples)
    for variant in plan.variants:
        path = built / "aces-2.1" / source.name / build.file_name(source, output, variant)
        result = build.error_statistics(build.through_file(path, samples), expected)
        # A 5-point cube is coarse, but it must be this transform and not another.
        assert 0.0 < result["mean"] < 100.0
    other = built / "aces-2.1" / "arri-logc4" / "arri-logc4_to_srgb_untonemapped_5.cube"
    assert build.error_statistics(build.through_file(other, samples), expected)["mean"] > 100.0


# --- the files -------------------------------------------------------------------


def test_cube_file_has_the_header_then_the_table(plan, built):
    path = built / "aces-2.1/apple-log/apple-log_to_rec709_aces2-sdr-100nit-rec709_5.cube"
    data = path.read_bytes()
    assert b"\r" not in data
    text = data.decode("ascii")
    header = build.cube_header(plan, plan.inputs[0], plan.outputs[0])
    assert text.startswith(header + "LUT_3D_SIZE 5\n")
    assert len(text[len(header) :].splitlines()) == 1 + 5**3


def test_clf_file_carries_the_same_facts(plan, built):
    text = (built / "aces-2.1/apple-log/apple-log_to_srgb_untonemapped_5.clf").read_text("utf-8")
    assert "<Description>Apple Log to sRGB - Display, Un-tone-mapped</Description>" in text
    for line in build.header_lines(plan, plan.inputs[0], plan.outputs[1]):
        assert f"<Description>{line}</Description>" in text
    assert "<LUT3D" in text


def test_folder_index_lists_every_file_with_its_checksum(built):
    index = json.loads((built / "aces-2.1/apple-log/index.json").read_text("utf-8"))
    assert index["library"] == "9.8.7"
    assert index["config"] == "studio-config-v5.0.0_aces-v2.1_ocio-v2.6"
    assert index["opencolorio"] == ocio.__version__
    assert index["input"] == {"name": "apple-log", "colorspace": "Apple Log"}
    paths = [entry["path"] for entry in index["files"]]
    assert paths == sorted(paths) and len(paths) == 5
    first = index["files"][0]
    data = (built / first["path"]).read_bytes()
    assert first == {
        "path": "aces-2.1/apple-log/apple-log_to_g22-rec709_video-colorimetric.clf",
        "format": "clf",
        "size": None,
        "input": "Apple Log",
        "display": "Gamma 2.2 Rec.709 - Display",
        "view": "Video (colorimetric)",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "error": first["error"],
    }
    sets = {"typical", "saturated", "greys", "cube"}
    assert set(first["error"]) == {"as-written"}
    assert set(first["error"]["as-written"]) == sets
    assert set(first["error"]["as-written"]["typical"]) == {"mean", "p99", "max", "over4", "over10"}
    cube = next(entry for entry in index["files"] if entry["format"] == "cube")
    assert list(cube["error"]) == ["tetrahedral", "trilinear"]
    assert set(cube["error"]["trilinear"]) == sets


def test_folder_readme_has_a_row_per_file(built):
    text = (built / "aces-2.1/apple-log/README.md").read_text("utf-8")
    assert text.startswith("# Apple Log\n")
    assert "do not edit" in text and "approximation" in text
    rows = [line for line in text.splitlines() if line.startswith("| [")]
    assert len(rows) == 5
    assert rows[0].startswith(
        "| [apple-log_to_g22-rec709_video-colorimetric.clf]"
        "(apple-log_to_g22-rec709_video-colorimetric.clf) | Gamma 2.2 Rec.709 - Display | "
        "Video (colorimetric) | direct | 0.00 / "
    )
    assert rows[1].startswith(
        "| [apple-log_to_rec709_aces2-sdr-100nit-rec709_5.clf]"
        "(apple-log_to_rec709_aces2-sdr-100nit-rec709_5.clf) | Rec.1886 Rec.709 - Display | "
        "ACES 2.0 - SDR 100 nits (Rec.709) | 5 | "
    )


def statistics(mean: float) -> dict[str, float]:
    return {"mean": mean, "p99": 2.345, "max": 10.0, "over4": 1.5, "over10": 0.25}


def test_error_cells():
    sets = {"typical": statistics(1.0), "saturated": statistics(3.0), "greys": statistics(0.5)}
    assert build.error_cells({"as-written": sets}) == [
        "1.00 / 2.35 / 10.00",
        "1.50% / 0.25%",
        "2.35 / 0.25%",
        "10.00",
        "",
    ]
    other = {"typical": statistics(1.4), "greys": statistics(0.7)}
    assert build.error_cells({"tetrahedral": sets, "trilinear": other})[4] == "1.40 / 10.00"
    assert build.headline({"tetrahedral": sets, "trilinear": other}) == sets["typical"]


def test_test_sets(plan, config):
    sets = build.test_sets(config, plan, plan.inputs[0])
    assert list(sets) == ["typical", "saturated", "greys", "cube"]
    assert numpy.array_equal(sets["typical"], build.sample_colors(config, plan, plan.inputs[0]))
    assert sets["saturated"].shape == (40, 3) and sets["cube"].shape == (200, 3)
    greys = sets["greys"]
    assert greys.shape == (4096, 3) and greys[0, 0] == 0.0 and greys[-1, 2] == 1.0
    assert numpy.array_equal(greys[:, 0], greys[:, 1])
    for samples in sets.values():
        assert samples.dtype == numpy.float32
        assert samples.min() >= 0.0 and samples.max() <= 1.0
    again = build.test_sets(config, plan, plan.inputs[0])
    assert all(numpy.array_equal(sets[name], again[name]) for name in sets)
    # A saturated color is a pure primary or secondary in linear Rec.709.
    linear = sets["saturated"].copy()
    config.getProcessor(plan.inputs[0].colorspace, build.SAMPLE_SPACE).getDefaultCPUProcessor().applyRGB(linear)
    assert (numpy.abs(linear).min(axis=1) < 1e-3).all()


def test_a_cube_is_measured_both_ways_and_trilinear_differs(plan, config, built):
    source, output = plan.inputs[0], plan.outputs[0]
    path = built / "aces-2.1/apple-log/apple-log_to_rec709_aces2-sdr-100nit-rec709_5.cube"
    sets = build.test_sets(config, plan, source)
    expected = {name: build.reference(config, source, output, s) for name, s in sets.items()}
    error = build.measure(path, plan.variants[0], sets, expected)
    assert list(error) == ["tetrahedral", "trilinear"]
    assert error["tetrahedral"]["typical"] != error["trilinear"]["typical"]


def test_tetrahedral_clf(plan, built):
    text = (built / "aces-2.1/apple-log/apple-log_to_rec709_aces2-sdr-100nit-rec709_5.clf").read_text()
    assert text.count('<LUT3D interpolation="tetrahedral" ') == 1
    with pytest.raises(build.BuildError, match="exactly one LUT3D"):
        build.tetrahedral_clf("<ProcessList></ProcessList>")
    with pytest.raises(build.BuildError, match="exactly one LUT3D"):
        build.tetrahedral_clf("<LUT3D a><LUT3D b>")


def test_root_index_joins_the_folders(built):
    index = json.loads((built / "index.json").read_text("utf-8"))
    assert index["inputs"] == [
        {"name": "apple-log", "colorspace": "Apple Log"},
        {"name": "arri-logc4", "colorspace": "ARRI LogC4"},
    ]
    assert len(index["files"]) == 10
    assert index["error_unit"].startswith("10-bit code values")


def test_checksums_match_the_files(built):
    lines = (built / "SHA256SUMS").read_text("utf-8").splitlines()
    assert len(lines) == 10
    assert lines == sorted(lines, key=lambda line: line.split("  ", 1)[1])
    for line in lines:
        digest, path = line.split("  ", 1)
        assert hashlib.sha256((built / path).read_bytes()).hexdigest() == digest


def test_index_markdown(built):
    text = (built / "index.md").read_text("utf-8")
    assert "10 files, baked from the OpenColorIO config" in text
    assert "`aces-2.1/<input>/<input>_to_<display>_<view>_<size>.<extension>`" in text
    assert "Each input and output pair comes as: `_5.cube`, `_5.clf`." in text
    assert "| [`apple-log`](aces-2.1/apple-log/README.md) | Apple Log | 5 |" in text
    assert "| `srgb` | `untonemapped` | sRGB - Display | Un-tone-mapped | baked |" in text
    assert (
        "| `g22-rec709` | `video-colorimetric` | Gamma 2.2 Rec.709 - Display | "
        "Video (colorimetric) | direct |"
    ) in text
    assert "`aces-2.1/<input>/<input>_to_<display>_<view>.clf`" in text


def test_llms_text_links_exist(built):
    text = (built / "llms.txt").read_text("utf-8")
    assert "- [arri-logc4](aces-2.1/arri-logc4/README.md): ARRI LogC4; " in text
    assert '- `srgb_untonemapped`: display "sRGB - Display", view "Un-tone-mapped"' in text
    for target in ("index.json", "index.md", "SHA256SUMS", "aces-2.1/apple-log/index.json"):
        assert f"]({target})" in text
        assert (built / target).is_file()


def test_a_rebuild_gives_the_same_bytes(built, tmp_path):
    (tmp_path / "luts.toml").write_text(PLAN_TEXT, encoding="utf-8")
    assert build.main([], root=tmp_path) == 0
    for name in ("SHA256SUMS", "index.json", "index.md", "llms.txt"):
        assert (tmp_path / name).read_bytes() == (built / name).read_bytes()


# --- the command line --------------------------------------------------------------


def write_plan(root: Path, text: str = PLAN_TEXT) -> Path:
    (root / "luts.toml").write_text(text, encoding="utf-8")
    return root


def test_main_builds_one_input_without_the_root_indexes(tmp_path, capsys):
    assert build.main(["--input", "arri-logc4"], root=write_plan(tmp_path)) == 0
    assert capsys.readouterr().out == "aces-2.1/arri-logc4: 5 files\n"
    assert (tmp_path / "aces-2.1/arri-logc4/index.json").is_file()
    assert not (tmp_path / "aces-2.1/apple-log").exists()
    assert not (tmp_path / "index.json").exists()


def test_main_index_only_needs_the_folder_indexes(built, tmp_path, capsys):
    write_plan(tmp_path)
    for name in ("apple-log", "arri-logc4"):
        (tmp_path / "aces-2.1" / name).mkdir(parents=True)
        (tmp_path / "aces-2.1" / name / "index.json").write_bytes(
            (built / "aces-2.1" / name / "index.json").read_bytes()
        )
    assert build.main(["--index"], root=tmp_path) == 0
    assert capsys.readouterr().out == "indexes written\n"
    assert (tmp_path / "SHA256SUMS").read_bytes() == (built / "SHA256SUMS").read_bytes()


def test_main_index_refuses_a_missing_folder_index(tmp_path, capsys):
    assert build.main(["--index"], root=write_plan(tmp_path)) == 1
    assert "aces-2.1/apple-log/index.json is missing; build that input" in capsys.readouterr().err


def test_main_index_refuses_a_folder_built_from_other_versions(built, tmp_path, capsys):
    write_plan(tmp_path, changed('version = "9.8.7"', 'version = "9.8.8"'))
    for name in ("apple-log", "arri-logc4"):
        (tmp_path / "aces-2.1" / name).mkdir(parents=True)
        (tmp_path / "aces-2.1" / name / "index.json").write_bytes(
            (built / "aces-2.1" / name / "index.json").read_bytes()
        )
    assert build.main(["--index"], root=tmp_path) == 1
    assert "was made from other versions; rebuild that input" in capsys.readouterr().err


def test_main_lists_inputs(tmp_path, capsys):
    assert build.main(["--list-inputs"], root=write_plan(tmp_path)) == 0
    assert capsys.readouterr().out == '["apple-log", "arri-logc4"]\n'


def test_main_prints_the_folder(tmp_path, capsys):
    assert build.main(["--folder"], root=write_plan(tmp_path)) == 0
    assert capsys.readouterr().out == "aces-2.1\n"


def test_main_refuses_an_unknown_input(tmp_path, capsys):
    assert build.main(["--input", "nope"], root=write_plan(tmp_path)) == 1
    assert capsys.readouterr().err == "build.py: luts.toml has no input named 'nope'\n"


def test_main_fails_when_a_file_is_over_its_limit(tmp_path, capsys):
    write_plan(tmp_path, changed("5 = 500.0", "5 = 0.001"))
    assert build.main(["--input", "apple-log"], root=tmp_path) == 1
    error = capsys.readouterr().err
    assert "mean error" in error and "is over the loose limit 0.001 for size 5" in error


def test_a_cube_is_three_dimensional_even_without_channel_crosstalk():
    # Apple Log and Rec.2100 share primaries, so this transform works on each
    # channel alone. OpenColorIO's "resolve_cube" writer then writes a 1D table,
    # which a reader that expects LUT_3D_SIZE refuses; "iridas_cube" does not.
    plan = build.parse_plan((build.ROOT / "luts.toml").read_text(encoding="utf-8"))
    config = build.load_config(plan)
    output = build.Output(
        "rec2100-pq", "untonemapped", "Rec.2100-PQ - Display", "Un-tone-mapped", "not-tone-mapped"
    )
    text = build.bake(config, plan, plan.inputs[0], output, build.Variant("cube", 5))
    assert plan.inputs[0].colorspace == "Apple Log"
    assert "LUT_3D_SIZE 5\n" in text
    assert "LUT_1D_SIZE" not in text


def test_a_direct_file_holds_the_steps_and_is_close_to_exact(plan, config, built):
    source, output = plan.inputs[0], plan.outputs[2]
    path = built / "aces-2.1/apple-log/apple-log_to_g22-rec709_video-colorimetric.clf"
    text = path.read_text("utf-8")
    assert "<LUT3D" not in text and "<Matrix" in text
    assert "<Description>Apple Log to Gamma 2.2 Rec.709 - Display, Video (colorimetric)</Description>" in text
    for line in build.header_lines(plan, source, output):
        assert f"<Description>{line}</Description>" in text
    samples = build.sample_colors(config, plan, source)
    expected = build.reference(config, source, output, samples)
    assert build.error_statistics(build.through_file(path, samples), expected)["max"] < 0.01
    assert text == build.bake(config, plan, source, output, build.DIRECT)


def test_a_direct_output_refuses_a_step_clf_cannot_hold(plan, config):
    output = build.Output(
        "rec2100-hlg", "untonemapped", "Rec.2100-HLG - Display", "Un-tone-mapped", "loose", True
    )
    with pytest.raises(build.BuildError, match="cannot be written as a direct CLF") as raised:
        build.bake(config, plan, plan.inputs[1], output, build.DIRECT)
    assert "arri-logc4_to_rec2100-hlg_untonemapped.clf" in str(raised.value)


def test_naming_lines_without_a_direct_output(plan):
    import dataclasses

    baked_only = dataclasses.replace(plan, outputs=plan.outputs[:2])
    assert len(build.naming_lines(baked_only)) == 2
    assert len(build.naming_lines(plan)) == 3


def test_a_direct_file_says_it_is_not_baked(plan):
    baked = build.header_lines(plan, plan.inputs[0], plan.outputs[0])[-1]
    direct = build.header_lines(plan, plan.inputs[0], plan.outputs[2])[-1]
    assert "A baked approximation." in baked and "not a baked table" not in baked
    assert "The steps of the transform, not a baked table." in direct
    assert "baked approximation" not in direct
