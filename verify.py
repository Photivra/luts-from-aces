"""Check the committed LUT files against the indexes and against a fresh bake.

Two checks, both read-only:

* The files check (always run): every file an input folder's ``index.json``
  lists is there, with the listed length and SHA-256; the folder holds no LUT
  file the index does not list; its ``README.md`` is what ``build.py`` writes; and the root ``index.json``, ``index.md``,
  ``llms.txt`` and ``SHA256SUMS`` are what ``build.py --index`` writes.
* The rebuild check (``--rebuild``): every file is baked again in memory and
  compared with the committed one. On the reference platform (Linux x86-64, the
  runner image the build workflow pins) the bytes must be equal. Other platforms
  give slightly different numbers (measured: up to 0.0017, docs/PLATFORMS.md),
  so ``--tolerance`` compares the numbers within a limit instead; everything
  that is not a number must still be equal.

Usage::

    python verify.py                                  # files check, all inputs
    python verify.py --rebuild                        # and an exact rebuild
    python verify.py --rebuild --tolerance 0.005      # on another platform
    python verify.py --input apple-log --rebuild      # one input folder
"""

from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import re
import sys
from pathlib import Path

import numpy

import build

#: A number as OpenColorIO writes it in a ``.cube`` or a CLF: digits with an
#: optional sign, fraction and exponent. A digit inside a word (``LUT_3D_SIZE``,
#: ``v2.6``) is not matched.
NUMBER = re.compile(r"(?<![\w.+-])[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w.])")

#: The extensions of LUT files, from the formats ``build.py`` knows.
LUT_EXTENSIONS = tuple(f".{extension}" for _, extension in build.FORMATS.values())


def check_folder(plan: build.Plan, root: Path, index: dict) -> list[str]:
    """Check one input folder's files against its ``index.json``.

    :returns: one line per problem: a missing file, a wrong length or SHA-256,
        a LUT file the index does not list, or a ``README.md`` that is missing
        or is not what ``build.py`` writes from the index.
    """
    problems = []
    listed = set()
    for entry in index["files"]:
        path = root / entry["path"]
        listed.add(path.name)
        if not path.is_file():
            problems.append(f"{entry['path']}: missing")
            continue
        data = path.read_bytes()
        if len(data) != entry["bytes"]:
            problems.append(f"{entry['path']}: {len(data)} bytes, the index says {entry['bytes']}")
        elif hashlib.sha256(data).hexdigest() != entry["sha256"]:
            problems.append(f"{entry['path']}: SHA-256 differs from the index")
    folder = root / Path(index["files"][0]["path"]).parent
    source = build.Input(index["input"]["name"], index["input"]["colorspace"])
    readme = folder / "README.md"
    shown = readme.relative_to(root).as_posix()
    if not readme.is_file():
        problems.append(f"{shown}: missing")
    elif readme.read_bytes() != build.folder_readme(plan, source, index["files"]).encode("utf-8"):
        problems.append(f"{shown}: differs from what build.py writes")
    for path in sorted(folder.iterdir()):
        if path.name.endswith(LUT_EXTENSIONS) and path.name not in listed:
            problems.append(f"{path.relative_to(root).as_posix()}: not in the folder's index.json")
    return problems


def check_root_indexes(plan: build.Plan, root: Path, indexes: list[dict]) -> list[str]:
    """Check that the root index files are what ``build.py --index`` writes.

    :returns: one line per root file that is missing or differs.
    """
    expected = {
        "index.json": build.to_json(build.root_index(plan, indexes)),
        "index.md": build.index_markdown(plan, indexes),
        "llms.txt": build.llms_text(plan, indexes),
        "SHA256SUMS": build.checksums(indexes),
    }
    problems = []
    for name, text in expected.items():
        path = root / name
        if not path.is_file():
            problems.append(f"{name}: missing")
        elif path.read_bytes() != text.encode("utf-8"):
            problems.append(f"{name}: differs from what build.py --index writes")
    return problems


def largest_difference(committed: str, fresh: str) -> float | None:
    """Compare two LUT files' numbers.

    :returns: the largest absolute difference between their numbers, or
        ``None`` when the files differ in anything but the value of a number
        (the text around the numbers, or how many numbers there are).
    """
    if NUMBER.sub("#", committed) != NUMBER.sub("#", fresh):
        return None
    first = numpy.array([float(text) for text in NUMBER.findall(committed)])
    second = numpy.array([float(text) for text in NUMBER.findall(fresh)])
    return float(numpy.abs(first - second).max(initial=0.0))


def check_rebuild(
    plan: build.Plan, config, root: Path, source: build.Input, tolerance: float
) -> list[str]:
    """Bake one input's files again and compare them with the committed files.

    :param tolerance: 0 asks for equal bytes; a larger value lets each number
        differ by up to that much.
    :returns: one line per file that is missing or differs by more.
    """
    problems = []
    for output in plan.outputs:
        for variant in build.variants_of(plan, output):
            name = build.file_name(source, output, variant)
            shown = f"{plan.folder}/{source.name}/{name}"
            path = root / plan.folder / source.name / name
            if not path.is_file():
                problems.append(f"{shown}: missing")
                continue
            committed = path.read_bytes()
            fresh = build.bake(config, plan, source, output, variant)
            if committed == fresh.encode("utf-8"):
                continue
            if tolerance == 0:
                problems.append(f"{shown}: a fresh bake gives different bytes")
                continue
            difference = largest_difference(committed.decode("utf-8"), fresh)
            if difference is None:
                problems.append(f"{shown}: a fresh bake differs in more than its numbers")
            elif difference > tolerance:
                problems.append(
                    f"{shown}: a fresh bake differs by {difference:.7f}, over {tolerance}"
                )
    return problems


def main(arguments: list[str] | None = None, root: Path = build.ROOT) -> int:
    """Run the checks.

    :param arguments: the command line, without the program name.
    :param root: the folder that holds ``luts.toml`` and the files.
    :returns: 0 when nothing is wrong, 1 otherwise, with each problem printed.
    """
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument(
        "--input", action="append", default=[], metavar="NAME",
        help="check only this input folder (may be given more than once); "
        "the root indexes are then not checked",
    )
    parser.add_argument(
        "--rebuild", action="store_true", help="also bake every file again and compare"
    )
    parser.add_argument(
        "--tolerance", type=float, default=0.0, metavar="VALUE",
        help="with --rebuild: let each number differ by up to this much (default 0: equal bytes)",
    )
    options = parser.parse_args(arguments)
    try:
        plan = build.parse_plan((root / "luts.toml").read_text(encoding="utf-8"))
        chosen = build.select_inputs(plan, options.input) if options.input else list(plan.inputs)
        chosen_plan = dataclasses.replace(plan, inputs=tuple(chosen))
        indexes = build.read_folder_indexes(chosen_plan, root)
        problems = []
        for index in indexes:
            problems += check_folder(plan, root, index)
        if not options.input:
            problems += check_root_indexes(plan, root, indexes)
        if options.rebuild:
            config = build.load_config(plan)
            build.check_plan_against_config(plan, config)
            for source in chosen:
                problems += check_rebuild(plan, config, root, source, options.tolerance)
    except build.BuildError as error:
        print(f"verify.py: {error}", file=sys.stderr)
        return 1
    for problem in problems:
        print(f"verify.py: {problem}", file=sys.stderr)
    if problems:
        print(f"verify.py: {len(problems)} problems", file=sys.stderr)
        return 1
    files = sum(len(index["files"]) for index in indexes)
    print(f"{files} files checked" + (" and rebuilt" if options.rebuild else ""))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
