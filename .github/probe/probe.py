"""Throwaway probe for the first build step. It is deleted once build.py exists.

``hashes``: bake a few LUTs and print their SHA-256, so runs on different
operating systems and processors can be compared with the Linux x86-64 reference.

``size <folder>``: bake every output for one input into a folder, to measure
what one input folder weighs as files and inside git.
"""

import hashlib
import sys
import time
from pathlib import Path

import PyOpenColorIO as ocio

CONFIG = "studio-config-v5.0.0_aces-v2.1_ocio-v2.6"
DISPLAY = "Rec.1886 Rec.709 - Display"
VIEW = "ACES 2.0 - SDR 100 nits (Rec.709)"
CUBE = "resolve_cube"
CLF = "Academy/ASC Common LUT Format"

# Measured on Linux x86-64 with opencolorio 2.6.0 from PyPI on 2026-12-24.
CASES = [
    ("Apple Log", CUBE, 33),
    ("Apple Log", CUBE, 65),
    ("S-Log3 S-Gamut3.Cine", CUBE, 33),
    ("ARRI LogC4", CUBE, 33),
    ("Apple Log", CLF, 33),
]


def bake(config, source, display, view, file_format, size):
    baker = ocio.Baker()
    baker.setConfig(config)
    baker.setFormat(file_format)
    baker.setInputSpace(source)
    baker.setDisplayView(display, view)
    baker.setCubeSize(size)
    return baker.bake()


def hashes(config):
    for source, file_format, size in CASES:
        text = bake(config, source, DISPLAY, VIEW, file_format, size)
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        print(f"{digest}  {source} | {file_format} | {size}")


def size(config, folder):
    folder.mkdir(parents=True, exist_ok=True)
    started = time.time()
    count = 0
    for display in config.getDisplays():
        for view in config.getViews(display):
            if view == "Raw":
                continue
            count += 1
            for file_format, points, suffix in ((CUBE, 33, "cube"), (CUBE, 65, "cube"), (CLF, 65, "clf")):
                text = bake(config, "Apple Log", display, view, file_format, points)
                name = f"apple-log_to_output-{count:02d}_{points}.{suffix}"
                (folder / name).write_text(text, encoding="utf-8", newline="\n")
    print(f"baked {count} outputs, {count * 3} files in {time.time() - started:.1f} s")


def main(arguments):
    config = ocio.Config.CreateFromBuiltinConfig(CONFIG)
    if arguments[:1] == ["hashes"]:
        hashes(config)
    elif arguments[:1] == ["size"] and len(arguments) == 2:
        size(config, Path(arguments[1]))
    else:
        raise SystemExit("usage: probe.py hashes | probe.py size <folder>")


if __name__ == "__main__":
    main(sys.argv[1:])
