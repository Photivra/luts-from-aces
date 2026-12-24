"""Bake the LUT files of this repository from the OpenColorIO config for ACES.

This script is the only thing that makes a LUT file. The GitHub workflows and a
person at home run it the same way::

    python build.py                    # every input, then the indexes
    python build.py --input apple-log  # one input folder
    python build.py --index            # only the indexes, from the folders' own

What it does for each input folder (one camera log format):

1. bakes every output in ``luts.toml`` in every variant (format and size) with
   OpenColorIO's ``Baker``;
2. adds a header that names the official color space, display and view, the
   config and the OpenColorIO version (OpenColorIO writes none);
3. measures the file against OpenColorIO's live transform;
4. writes the files and the folder's own ``index.json`` and ``README.md``.

``--index`` then joins the folders' ``index.json`` files into the root
``index.json``, ``index.md``, ``llms.txt`` and ``SHA256SUMS``. It reads no LUT
file, so it runs on a checkout that holds only the small files.

Nothing written here holds a date, a machine name or a path, so a rebuild from
the same pinned inputs gives the same bytes.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy
import PyOpenColorIO as ocio

#: The repository's root folder.
ROOT = Path(__file__).resolve().parent

#: A short name: lowercase letters, digits and hyphens. Underscores separate the
#: parts of a file name, so a short name never holds one.
SHORT_NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")

#: A folder name: a short name that may also hold dots, as ``aces-2.1``.
FOLDER_NAME = re.compile(r"[a-z0-9]+([.-][a-z0-9]+)*")

#: The longest line a ``.cube`` file may hold, without its newline, in bytes
#: (Adobe Cube LUT Specification 1.0, section 5.3).
CUBE_LINE_LIMIT = 250

#: The formats a variant may name, with OpenColorIO's baker name and the file
#: extension of each.
FORMATS = {
    "cube": ("iridas_cube", "cube"),
    "clf": ("Academy/ASC Common LUT Format", "clf"),
}

#: The color space the test colors are made in before they are encoded as the
#: input's log format.
SAMPLE_SPACE = "Linear Rec.709 (sRGB)"

#: The disclaimer every file carries.
DISCLAIMER = (
    "Not an official ACES or Academy product. {kind} "
    "Licence and notices: https://github.com/Photivra/luts-from-aces"
)

#: What :data:`DISCLAIMER` says a file is: a baked table, or a direct CLF.
BAKED_KIND = "A baked approximation."
# No apostrophe: a CLF would write it as an XML entity.
DIRECT_KIND = "The steps of the transform, not a baked table."


class BuildError(Exception):
    """A problem in ``luts.toml`` or in a bake, with a message for a person."""


@dataclass(frozen=True)
class Input:
    """One camera log format.

    :param name: the short name used in folder and file names.
    :param colorspace: the official color space name in the config.
    """

    name: str
    colorspace: str


@dataclass(frozen=True)
class Output:
    """One display and view pair.

    :param display_name: the display's short name.
    :param view_name: the view's short name.
    :param display: the official display name in the config.
    :param view: the official view name in the config.
    :param limits: the name of the group of mean error limits that applies.
    :param direct: write this output only as one CLF that holds the transform's
        own steps, instead of the plan's baked variants.
    """

    display_name: str
    view_name: str
    display: str
    view: str
    limits: str = "tone-mapped"
    direct: bool = False


@dataclass(frozen=True)
class Variant:
    """One file kind: a format at a cube size.

    :param format: a key of :data:`FORMATS`.
    :param size: the number of points along each edge of the cube, or ``None``
        for a file that holds the transform's own steps and no baked cube.
    """

    format: str
    size: int | None


@dataclass(frozen=True)
class Sampling:
    """How the error of a file is measured.

    :param count: the number of test colors.
    :param seed: the seed of the random generator, fixed so that a rebuild
        measures the same colors.
    :param stops_under: how many stops under middle grey the darkest color is.
    :param stops_over: how many stops over middle grey the brightest color is.
    """

    count: int
    seed: int
    stops_under: float
    stops_over: float


@dataclass(frozen=True)
class Plan:
    """Everything ``luts.toml`` says.

    :param version: this library's version.
    :param config: the full name of the built-in OpenColorIO config.
    :param folder: the folder that holds the input folders, as ``aces-2.1``.
    :param inputs: the camera log formats.
    :param outputs: the display and view pairs.
    :param variants: the file kinds.
    :param sampling: how the error is measured.
    :param mean_limits: the largest mean error allowed, in 10-bit code values,
        by group of outputs, then by cube size.
    """

    version: str
    config: str
    folder: str
    inputs: tuple[Input, ...]
    outputs: tuple[Output, ...]
    variants: tuple[Variant, ...]
    sampling: Sampling
    mean_limits: dict[str, dict[int, float]]


def _short(value: object, what: str) -> str:
    """Return ``value`` if it is a valid short name, else raise."""
    if not isinstance(value, str) or not SHORT_NAME.fullmatch(value):
        raise BuildError(
            f"luts.toml: {what} {value!r} is not a short name "
            "(lowercase letters, digits and hyphens)"
        )
    return value


def _folder(value: object) -> str:
    """Return ``value`` if it is a valid folder name, as ``aces-2.1``, else raise."""
    if not isinstance(value, str) or not FOLDER_NAME.fullmatch(value):
        raise BuildError(f"luts.toml: folder {value!r} is not a folder name such as 'aces-2.1'")
    return value


def _unique(names: list[str], what: str) -> None:
    """Raise if a name appears twice."""
    seen = set()
    for name in names:
        if name in seen:
            raise BuildError(f"luts.toml: {what} {name!r} appears twice")
        seen.add(name)


def parse_plan(text: str) -> Plan:
    """Read ``luts.toml``.

    :param text: the file's content.
    :raises BuildError: for a missing key, an unsafe or repeated short name, an
        unknown format or a size that is not a whole number from 2.
    """
    try:
        data = tomllib.loads(text)
        inputs = tuple(
            Input(_short(item["name"], "input name"), item["colorspace"])
            for item in data["inputs"]
        )
        outputs = tuple(
            Output(
                _short(item["display_name"], "display name"),
                _short(item["view_name"], "view name"),
                item["display"],
                item["view"],
                item.get("limits", "tone-mapped"),
                item.get("direct", False),
            )
            for item in data["outputs"]
        )
        variants = tuple(Variant(item["format"], item["size"]) for item in data["variants"])
        sampling = Sampling(
            data["sampling"]["count"],
            data["sampling"]["seed"],
            data["sampling"]["stops_under"],
            data["sampling"]["stops_over"],
        )
        mean_limits = {
            group: {
                (size if size == "direct" else int(size)): limit for size, limit in limits.items()
            }
            for group, limits in data["limits"].items()
        }
        plan = Plan(
            data["version"],
            data["config"],
            _folder(data["folder"]),
            inputs,
            outputs,
            variants,
            sampling,
            mean_limits,
        )
    except KeyError as error:
        raise BuildError(f"luts.toml: missing key {error.args[0]!r}") from error
    except tomllib.TOMLDecodeError as error:
        raise BuildError(f"luts.toml: {error}") from error
    _unique([item.name for item in plan.inputs], "input name")
    _unique([f"{item.display_name}_{item.view_name}" for item in plan.outputs], "output")
    _unique([f"{item.format} {item.size}" for item in plan.variants], "variant")
    for variant in plan.variants:
        if variant.format not in FORMATS:
            raise BuildError(f"luts.toml: unknown format {variant.format!r}")
        if not isinstance(variant.size, int) or variant.size < 2:
            raise BuildError(f"luts.toml: size {variant.size!r} is not a whole number from 2")
    for output in plan.outputs:
        if output.limits not in plan.mean_limits:
            raise BuildError(f"luts.toml: no group of limits named {output.limits!r}")
        for variant in variants_of(plan, output):
            if limit_key(variant) not in plan.mean_limits[output.limits]:
                raise BuildError(
                    f"luts.toml: no {output.limits} mean error limit for size {limit_key(variant)}"
                )
    return plan


#: The one file kind of a direct output: a CLF with no baked cube.
DIRECT = Variant("clf", None)


def variants_of(plan: Plan, output: Output) -> tuple[Variant, ...]:
    """Return the file kinds an output is written as."""
    return (DIRECT,) if output.direct else plan.variants


def limit_key(variant: Variant) -> int | str:
    """Return the key of a variant's mean error limit: its size, or ``"direct"``."""
    return "direct" if variant.size is None else variant.size


def file_name(source: Input, output: Output, variant: Variant) -> str:
    """Return a LUT's file name: input, ``to``, display, view and, for a baked file, size."""
    extension = FORMATS[variant.format][1]
    size = "" if variant.size is None else f"_{variant.size}"
    return f"{source.name}_to_{output.display_name}_{output.view_name}{size}.{extension}"


def load_config(plan: Plan):
    """Return the built-in OpenColorIO config that the plan names.

    :raises BuildError: when this OpenColorIO has no such config.
    """
    try:
        return ocio.Config.CreateFromBuiltinConfig(plan.config)
    except ocio.Exception as error:
        raise BuildError(
            f"OpenColorIO {ocio.__version__} has no built-in config {plan.config!r}"
        ) from error


def check_plan_against_config(plan: Plan, config) -> None:
    """Check that every name in the plan exists in the config.

    :raises BuildError: naming the first input, display or view that does not.
    """
    spaces = set(config.getColorSpaceNames())
    for source in plan.inputs:
        if source.colorspace not in spaces:
            raise BuildError(f"config has no color space {source.colorspace!r}")
    displays = set(config.getDisplays())
    for output in plan.outputs:
        if output.display not in displays:
            raise BuildError(f"config has no display {output.display!r}")
        if output.view not in set(config.getViews(output.display)):
            raise BuildError(
                f"config has no view {output.view!r} on display {output.display!r}"
            )


def title(source: Input, output: Output) -> str:
    """Return the one-line title of a LUT."""
    return f"{source.colorspace} to {output.display}, {output.view}"


def header_lines(plan: Plan, source: Input, output: Output) -> list[str]:
    """Return the facts every file carries, one per line, without markup.

    The last line says what the file is: a baked table, or, for a direct
    output, the transform's own steps.

    The library's version is not among them: a release that changes no
    table must not change the file. The indexes name the version.
    """
    return [
        f"Input: {source.colorspace}",
        f"Display: {output.display}",
        f"View: {output.view}",
        f"Config: {plan.config}",
        f"OpenColorIO: {ocio.__version__}",
        DISCLAIMER.format(kind=DIRECT_KIND if output.direct else BAKED_KIND),
    ]


def cube_header(plan: Plan, source: Input, output: Output) -> str:
    """Return the ``TITLE`` and comment lines that go in front of a ``.cube``.

    Only ``TITLE`` and ``#`` comments are used; both are in the Cube LUT
    specification. Every line is printable ASCII and at most
    :data:`CUBE_LINE_LIMIT` bytes.

    :raises BuildError: for a line that is too long, not ASCII, or a title that
        holds a double quote.
    """
    name = title(source, output)
    if '"' in name:
        raise BuildError(f"title holds a double quote: {name}")
    lines = [f'TITLE "{name}"'] + [f"# {line}" for line in header_lines(plan, source, output)]
    for line in lines:
        if not line.isascii() or not line.isprintable():
            raise BuildError(f"header line is not printable ASCII: {line}")
        if len(line) > CUBE_LINE_LIMIT:
            raise BuildError(f"header line is over {CUBE_LINE_LIMIT} bytes: {line}")
    return "\n".join(lines) + "\n"


def bake(config, plan: Plan, source: Input, output: Output, variant: Variant) -> str:
    """Bake one file and return its text, header included.

    A ``.cube`` gets :func:`cube_header` in front. A CLF carries the same facts
    in ``Description`` elements, written by OpenColorIO. A direct file is not
    baked: OpenColorIO writes the transform's own steps as CLF.

    :raises BuildError: when a direct output has a step CLF cannot hold.
    """
    if variant.size is None:
        transform = ocio.DisplayViewTransform(
            src=source.colorspace, display=output.display, view=output.view
        )
        group = config.getProcessor(transform).createGroupTransform()
        metadata = group.getFormatMetadata()
        metadata.addChildElement("Description", title(source, output))
        for line in header_lines(plan, source, output):
            metadata.addChildElement("Description", line)
        try:
            return group.write(FORMATS["clf"][0], config)
        except ocio.Exception as error:
            raise BuildError(
                f"{file_name(source, output, variant)}: cannot be written as a direct CLF: {error}"
            ) from error
    baker = ocio.Baker()
    baker.setConfig(config)
    baker.setFormat(FORMATS[variant.format][0])
    baker.setInputSpace(source.colorspace)
    baker.setDisplayView(output.display, output.view)
    baker.setCubeSize(variant.size)
    if variant.format == "clf":
        metadata = baker.getFormatMetadata()
        metadata.addChildElement("Description", title(source, output))
        for line in header_lines(plan, source, output):
            metadata.addChildElement("Description", line)
        return tetrahedral_clf(baker.bake())
    return cube_header(plan, source, output) + baker.bake()


#: The start of a CLF's 3D table element, as OpenColorIO's baker writes it.
CLF_TABLE = "<LUT3D "


def tetrahedral_clf(text: str) -> str:
    """Return a baked CLF whose 3D table asks for tetrahedral interpolation.

    OpenColorIO's baker writes no ``interpolation`` attribute, and a reader then
    uses trilinear, which is measurably less exact (docs/ACCURACY.md). CLF
    allows ``interpolation="tetrahedral"`` on a ``LUT3D`` (ST 2136-1, the
    Common LUT Format specification, LUT3D attributes).

    :raises BuildError: when the text does not hold exactly one 3D table.
    """
    if text.count(CLF_TABLE) != 1:
        raise BuildError("a baked CLF must hold exactly one LUT3D")
    return text.replace(CLF_TABLE, CLF_TABLE + 'interpolation="tetrahedral" ')


def sample_colors(config, plan: Plan, source: Input) -> numpy.ndarray:
    """Return the test colors of an input, encoded in its log format.

    The colors are random linear Rec.709 colors from ``stops_under`` stops under
    middle grey (0.18) to ``stops_over`` stops over it, encoded with the config
    and clipped to the 0 to 1 range a LUT covers. They stand in for real
    footage; they are not footage.
    """
    sampling = plan.sampling
    generator = numpy.random.default_rng(sampling.seed)
    colors = generator.random((sampling.count, 3))
    stops = generator.uniform(-sampling.stops_under, sampling.stops_over, (sampling.count, 1))
    linear = (colors * 0.18 * 2.0**stops).astype(numpy.float32)
    config.getProcessor(SAMPLE_SPACE, source.colorspace).getDefaultCPUProcessor().applyRGB(linear)
    return numpy.clip(linear, 0.0, 1.0)


def reference(config, source: Input, output: Output, samples: numpy.ndarray) -> numpy.ndarray:
    """Return what OpenColorIO's live transform gives for the test colors."""
    values = samples.copy()
    processor = config.getProcessor(
        source.colorspace, output.display, output.view, ocio.TRANSFORM_DIR_FORWARD
    )
    processor.getDefaultCPUProcessor().applyRGB(values)
    return values


#: The ways a ``.cube`` file is measured: an application picks the interpolation.
CUBE_READS = {"tetrahedral": ocio.INTERP_TETRAHEDRAL, "trilinear": ocio.INTERP_LINEAR}

#: The one way a CLF file is measured: the file itself says how it is read.
CLF_READ = "as-written"

#: The Rec.709 primaries and secondaries: the most saturated colors of the test range.
SATURATED_HUES = ((1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 1, 0), (0, 1, 1), (1, 0, 1))

#: The number of steps of the grey ramp.
GREY_STEPS = 4096


def test_sets(config, plan: Plan, source: Input) -> dict[str, numpy.ndarray]:
    """Return the four sets of test colors of an input, encoded in its log format.

    * ``typical``: :func:`sample_colors`, random Rec.709 colors over the
      exposure range.
    * ``saturated``: pure Rec.709 primaries and secondaries over the same
      exposure range, the colors a 3D table follows worst.
    * ``greys``: a ramp of equal code values from 0 to 1, the whole grey axis
      of the file, below the camera's black and above its clipping included.
    * ``cube``: random code values over the whole 0 to 1 cube, most of which no
      camera records.
    """
    sampling = plan.sampling
    generator = numpy.random.default_rng(sampling.seed + 1)
    count = max(sampling.count // 10, 1)
    hues = numpy.array(SATURATED_HUES, dtype=numpy.float64)[generator.integers(0, 6, count)]
    stops = generator.uniform(-sampling.stops_under, sampling.stops_over, (count, 1))
    saturated = (hues * 0.18 * 2.0**stops).astype(numpy.float32)
    config.getProcessor(SAMPLE_SPACE, source.colorspace).getDefaultCPUProcessor().applyRGB(saturated)
    ramp = numpy.linspace(0.0, 1.0, GREY_STEPS, dtype=numpy.float32)
    return {
        "typical": sample_colors(config, plan, source),
        "saturated": numpy.clip(saturated, 0.0, 1.0),
        "greys": numpy.repeat(ramp[:, None], 3, axis=1),
        "cube": generator.random((max(sampling.count // 2, 1), 3), dtype=numpy.float32),
    }


def through_file(path: Path, samples: numpy.ndarray, interpolation=None) -> numpy.ndarray:
    """Return what a LUT file gives for the test colors.

    The file is read back from disk, so the measurement covers the file as
    written, header included.

    :param interpolation: how a ``.cube`` table is interpolated, a value of
        :data:`CUBE_READS`; ``None`` reads the file as it says itself (a CLF).
    """
    values = samples.copy()
    # OpenColorIO keeps files it has read by path; a file written again under
    # the same path would otherwise be measured from the old content.
    ocio.ClearAllCaches()
    if interpolation is None:
        transform = ocio.FileTransform(str(path))
    else:
        transform = ocio.FileTransform(str(path), interpolation=interpolation)
    ocio.Config.CreateRaw().getProcessor(transform).getDefaultCPUProcessor().applyRGB(values)
    return values


def error_statistics(measured: numpy.ndarray, expected: numpy.ndarray) -> dict[str, float]:
    """Return how far a file is from the reference, in 10-bit code values.

    One code value is 1/1023 of the output range. A color's error is that of
    its worst channel.

    :returns: ``mean`` (over all channel values), ``p99`` (the 99th percentile
        of the colors' errors), ``max`` (the largest), and ``over4`` and
        ``over10`` (the percentage of colors more than 4 and 10 code values off).
    """
    difference = numpy.abs(measured.astype(numpy.float64) - expected.astype(numpy.float64))
    difference *= 1023.0
    worst = difference.max(axis=1)
    return {
        "mean": round(float(difference.mean()), 3),
        "p99": round(float(numpy.percentile(worst, 99)), 3),
        "max": round(float(worst.max()), 3),
        "over4": round(float((worst > 4.0).mean() * 100.0), 3),
        "over10": round(float((worst > 10.0).mean() * 100.0), 3),
    }


def measure(path: Path, variant: Variant, sets: dict, expected: dict) -> dict[str, dict]:
    """Measure one file on every test set, in every way it is read.

    :param sets: the test colors, from :func:`test_sets`.
    :param expected: the reference for each set, from :func:`reference`.
    :returns: per way of reading (:data:`CUBE_READS` for a ``.cube``,
        :data:`CLF_READ` for a CLF), per set, :func:`error_statistics`.
    """
    reads = CUBE_READS if variant.format == "cube" else {CLF_READ: None}
    return {
        read: {
            name: error_statistics(through_file(path, samples, interpolation), expected[name])
            for name, samples in sets.items()
        }
        for read, interpolation in reads.items()
    }


def headline(error: dict[str, dict]) -> dict[str, float]:
    """Return the statistics the limit applies to: the typical set, read at its best."""
    return next(iter(error.values()))["typical"]


def build_input(plan: Plan, config, source: Input, root: Path) -> list[dict]:
    """Bake, write and measure every file of one input folder.

    Writes the LUT files, the folder's ``index.json`` and its ``README.md``.

    :returns: the folder's index entries, one per file, in file-name order.
    :raises BuildError: when a file's mean error is over the limit for its size.
    """
    folder = root / plan.folder / source.name
    folder.mkdir(parents=True, exist_ok=True)
    sets = test_sets(config, plan, source)
    entries = []
    for output in plan.outputs:
        expected = {
            name: reference(config, source, output, samples) for name, samples in sets.items()
        }
        for variant in variants_of(plan, output):
            name = file_name(source, output, variant)
            data = bake(config, plan, source, output, variant).encode("utf-8")
            path = folder / name
            path.write_bytes(data)
            error = measure(path, variant, sets, expected)
            limit = plan.mean_limits[output.limits][limit_key(variant)]
            if headline(error)["mean"] > limit:
                raise BuildError(
                    f"{name}: mean error {headline(error)['mean']} is over the {output.limits} limit "
                    f"{limit} for size {limit_key(variant)}"
                )
            entries.append(
                {
                    "path": f"{plan.folder}/{source.name}/{name}",
                    "format": variant.format,
                    "size": variant.size,
                    "input": source.colorspace,
                    "display": output.display,
                    "view": output.view,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "error": error,
                }
            )
    entries.sort(key=lambda entry: entry["path"])
    write_text(folder / "index.json", to_json(folder_index(plan, source, entries)))
    write_text(folder / "README.md", folder_readme(plan, source, entries))
    return entries


def folder_index(plan: Plan, source: Input, entries: list[dict]) -> dict:
    """Return the content of an input folder's ``index.json``."""
    return {
        "library": plan.version,
        "config": plan.config,
        "opencolorio": ocio.__version__,
        "input": {"name": source.name, "colorspace": source.colorspace},
        "files": entries,
    }


def to_json(value: object) -> str:
    """Return JSON text with a fixed layout, so that a rebuild gives the same bytes."""
    return json.dumps(value, indent=2, ensure_ascii=True, sort_keys=False) + "\n"


def write_text(path: Path, text: str) -> None:
    """Write text as UTF-8 with ``\\n`` line ends on every operating system."""
    path.write_bytes(text.encode("utf-8"))


def error_cells(error: dict[str, dict]) -> list[str]:
    """Return a file's table cells in its folder's ``README.md``.

    The cells are: typical colors as mean / 99th percentile / largest; the share
    of typical colors over 4 and over 10 code values; saturated colors as 99th
    percentile and share over 10; the largest error on greys; and, for a
    ``.cube``, the typical mean and the largest grey error with trilinear
    interpolation.
    """
    best = next(iter(error.values()))
    typical, saturated, greys = best["typical"], best["saturated"], best["greys"]
    cells = [
        f"{typical['mean']:.2f} / {typical['p99']:.2f} / {typical['max']:.2f}",
        f"{typical['over4']:.2f}% / {typical['over10']:.2f}%",
        f"{saturated['p99']:.2f} / {saturated['over10']:.2f}%",
        f"{greys['max']:.2f}",
    ]
    if "trilinear" in error:
        trilinear = error["trilinear"]
        cells.append(f"{trilinear['typical']['mean']:.2f} / {trilinear['greys']['max']:.2f}")
    else:
        cells.append("")
    return cells


def folder_readme(plan: Plan, source: Input, entries: list[dict]) -> str:
    """Return the ``README.md`` of an input folder: one table row per file."""
    lines = [
        f"# {source.colorspace}",
        "",
        f"LUT files that convert **{source.colorspace}** to each display and view of the "
        f"OpenColorIO config `{plan.config}`. Generated by `build.py`; do not edit.",
        "",
        "Every number is an error against OpenColorIO's live transform, in 10-bit code values "
        "(4 code values are one step of an 8-bit picture), on synthetic test colors. A color's "
        "error is that of its worst channel. What the columns mean, and what was not measured, "
        "is in [docs/ACCURACY.md](../../docs/ACCURACY.md); `index.json` has every number.",
        "",
        "- **Typical**: random Rec.709 colors. Mean / 99th percentile / largest.",
        "- **Over 4, over 10**: the share of typical colors more than 4 and 10 code values off.",
        "- **Saturated**: pure Rec.709 primaries and secondaries, where a table is weakest. "
        "99th percentile / share over 10.",
        "- **Greys**: the largest error on the grey axis.",
        "- **Trilinear**: a `.cube` read with trilinear interpolation instead of tetrahedral. "
        "Typical mean / largest grey error. The other columns of a `.cube` are tetrahedral.",
        "",
        "A file with a size is a baked table, an approximation. A file marked direct is a CLF "
        "that holds the transform's own steps instead of a table.",
        "",
        "| File | Display | View | Size | Typical | Over 4, over 10 | Saturated | Greys "
        "| Trilinear |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in entries:
        name = entry["path"].rsplit("/", 1)[-1]
        lines.append(
            f"| [{name}]({name}) | {entry['display']} | {entry['view']} | "
            f"{entry['size'] or 'direct'} | " + " | ".join(error_cells(entry["error"])) + " |"
        )
    return "\n".join(lines) + "\n"


def read_folder_indexes(plan: Plan, root: Path) -> list[dict]:
    """Read each input folder's ``index.json``, in the plan's order.

    :raises BuildError: when a folder has none, or when one was made from a
        different config, library version or OpenColorIO than this build.
    """
    indexes = []
    for source in plan.inputs:
        path = root / plan.folder / source.name / "index.json"
        if not path.is_file():
            raise BuildError(f"{plan.folder}/{source.name}/index.json is missing; build that input")
        index = json.loads(path.read_text(encoding="utf-8"))
        expected = (plan.version, plan.config, ocio.__version__)
        if (index["library"], index["config"], index["opencolorio"]) != expected:
            raise BuildError(
                f"{plan.folder}/{source.name}/index.json was made from other versions; "
                "rebuild that input"
            )
        indexes.append(index)
    return indexes


def root_index(plan: Plan, indexes: list[dict]) -> dict:
    """Return the content of the root ``index.json``: every file of every input."""
    return {
        "library": plan.version,
        "config": plan.config,
        "opencolorio": ocio.__version__,
        "error_unit": "10-bit code values (1/1023 of the output range), against the live "
        "transform; a color's error is that of its worst channel",
        "error_layout": "error[read][set]: read is tetrahedral or trilinear for a .cube and "
        "as-written for a CLF; set is typical, saturated, greys or cube; over4 and over10 are "
        "the percentage of colors more than 4 and 10 code values off (docs/ACCURACY.md)",
        "inputs": [index["input"] for index in indexes],
        "files": [entry for index in indexes for entry in index["files"]],
    }


def checksums(indexes: list[dict]) -> str:
    """Return ``SHA256SUMS``: one ``sha256sum`` line per LUT file, in path order."""
    files = sorted(
        (entry for index in indexes for entry in index["files"]), key=lambda entry: entry["path"]
    )
    return "".join(f"{entry['sha256']}  {entry['path']}\n" for entry in files)


def naming_lines(plan: Plan) -> list[str]:
    """Return the Markdown that explains how a file's path is put together."""
    variants = ", ".join(
        f"`_{variant.size}.{FORMATS[variant.format][1]}`" for variant in plan.variants
    )
    lines = [
        "A file's path is "
        f"`{plan.folder}/<input>/<input>_to_<display>_<view>_<size>.<extension>`.",
        f"Each input and output pair comes as: {variants}.",
    ]
    if any(output.direct for output in plan.outputs):
        lines.append(
            "An output marked direct comes as one file, "
            f"`{plan.folder}/<input>/<input>_to_<display>_<view>.clf`: a CLF that holds the "
            "transform's own steps instead of a baked cube."
        )
    return lines


def output_table(plan: Plan) -> list[str]:
    """Return a Markdown table of the outputs: short names and official names."""
    lines = [
        "| `<display>` | `<view>` | Display in the config | View in the config | Files |",
        "| --- | --- | --- | --- | --- |",
    ]
    for output in plan.outputs:
        lines.append(
            f"| `{output.display_name}` | `{output.view_name}` | {output.display} | {output.view} | "
            f"{'direct' if output.direct else 'baked'} |"
        )
    return lines


def index_markdown(plan: Plan, indexes: list[dict]) -> str:
    """Return ``index.md``: the inputs, the outputs and how to find a file."""
    count = sum(len(index["files"]) for index in indexes)
    lines = [
        "# Index of LUT files",
        "",
        f"{count} files, baked from the OpenColorIO config `{plan.config}` with OpenColorIO "
        f"{ocio.__version__}. Generated by `build.py`; do not edit. Every file with its "
        "checksum and measured error is in [`index.json`](index.json).",
        "",
        *naming_lines(plan),
        "",
        "## Inputs",
        "",
        "| `<input>` | Color space in the config | Files |",
        "| --- | --- | --- |",
    ]
    for index in indexes:
        name = index["input"]["name"]
        lines.append(
            f"| [`{name}`]({plan.folder}/{name}/README.md) | {index['input']['colorspace']} | "
            f"{len(index['files'])} |"
        )
    lines += ["", "## Outputs", "", *output_table(plan)]
    return "\n".join(lines) + "\n"


def llms_text(plan: Plan, indexes: list[dict]) -> str:
    """Return ``llms.txt``: the documents, then how an agent finds a LUT file."""
    lines = [
        "# luts-from-aces",
        "",
        "> LUT files baked from the official OpenColorIO Studio config for ACES, and the code "
        "that makes them. Each file is a baked approximation of an ACES transform. Not an "
        "official ACES or Academy product.",
        "",
        "## Documents",
        "",
        "- [README](README.md): what the repository is and how to rebuild the files",
        "- [Building and checking the files](docs/BUILDING.md): the build workflow, build.py "
        "and verify.py",
        "- [Accuracy](docs/ACCURACY.md): how each file's error is measured and what was measured",
        "- [Platforms](docs/PLATFORMS.md): the reference platform and how far others differ",
        "- [Releasing](docs/RELEASING.md): versions, the release workflow, using a file in an app",
        "- [Agent rules](AGENTS.md): the rules every change follows",
        "- [Third-party material](THIRD_PARTY.md): versions, licences and sources",
        "- [Notice](NOTICE): the works the files are baked from",
        "- [Contributing](CONTRIBUTING.md): how to report a problem",
        "- [Changelog](CHANGELOG.md)",
        "",
        "## Finding a LUT file",
        "",
        "- [index.json](index.json): every file with its official color space, display and "
        "view names, size, SHA-256 and measured error",
        "- [index.md](index.md): the same lists as tables",
        "- [SHA256SUMS](SHA256SUMS): the checksum of every LUT file",
        "",
        *naming_lines(plan),
        "",
        "## Inputs",
        "",
    ]
    for index in indexes:
        name = index["input"]["name"]
        lines.append(
            f"- [{name}]({plan.folder}/{name}/README.md): {index['input']['colorspace']}; "
            f"all its files are listed in [{plan.folder}/{name}/index.json]"
            f"({plan.folder}/{name}/index.json)"
        )
    lines += ["", "## Outputs", ""]
    for output in plan.outputs:
        lines.append(
            f"- `{output.display_name}_{output.view_name}`: display \"{output.display}\", "
            f"view \"{output.view}\""
        )
    return "\n".join(lines) + "\n"


def build_indexes(plan: Plan, root: Path) -> None:
    """Write the root ``index.json``, ``index.md``, ``llms.txt`` and ``SHA256SUMS``."""
    indexes = read_folder_indexes(plan, root)
    write_text(root / "index.json", to_json(root_index(plan, indexes)))
    write_text(root / "index.md", index_markdown(plan, indexes))
    write_text(root / "llms.txt", llms_text(plan, indexes))
    write_text(root / "SHA256SUMS", checksums(indexes))


def select_inputs(plan: Plan, names: list[str]) -> list[Input]:
    """Return the plan's inputs with the given short names, in the plan's order.

    :raises BuildError: for a name the plan does not have.
    """
    known = {source.name for source in plan.inputs}
    for name in names:
        if name not in known:
            raise BuildError(f"luts.toml has no input named {name!r}")
    return [source for source in plan.inputs if source.name in names]


def main(arguments: list[str] | None = None, root: Path = ROOT) -> int:
    """Run the build.

    :param arguments: the command line, without the program name.
    :param root: the folder that holds ``luts.toml`` and receives the files.
    :returns: 0 on success, 1 on a :class:`BuildError`, with its message printed.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--input", action="append", default=[], metavar="NAME",
        help="build only this input folder (may be given more than once)",
    )
    parser.add_argument(
        "--index", action="store_true",
        help="write only the root indexes, from the input folders' own index.json files",
    )
    parser.add_argument(
        "--list-inputs", action="store_true", help="print the inputs' short names as JSON"
    )
    parser.add_argument(
        "--folder", action="store_true", help="print the folder that holds the input folders"
    )
    options = parser.parse_args(arguments)
    try:
        plan = parse_plan((root / "luts.toml").read_text(encoding="utf-8"))
        if options.list_inputs:
            print(json.dumps([source.name for source in plan.inputs]))
            return 0
        if options.folder:
            print(plan.folder)
            return 0
        if not options.index:
            config = load_config(plan)
            check_plan_against_config(plan, config)
            chosen = select_inputs(plan, options.input) if options.input else list(plan.inputs)
            for source in chosen:
                entries = build_input(plan, config, source, root)
                print(f"{plan.folder}/{source.name}: {len(entries)} files")
        if options.index or not options.input:
            build_indexes(plan, root)
            print("indexes written")
    except BuildError as error:
        print(f"build.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
