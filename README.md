# luts-from-aces

Ready-made LUT files baked from the official OpenColorIO (OCIO) Studio config for ACES, for
people who want a LUT file without setting up OCIO, together with the code that makes them.

**Status: in development.** The LUT files are being added. The plan is in
[Photivra/apps#484](https://github.com/Photivra/apps/issues/484).

**Not an official ACES product.** This is not an official ACES, Academy of Motion Picture Arts
and Sciences or Academy Software Foundation product, and it is not endorsed by them. "ACES" names
the source of the color transforms.

## What it holds

- Every camera log input in the config (15) to every display and view in the config (42).
- Each as a `.cube` file at 33 points, a `.cube` file at 65 points, and a CLF file at 65 points:
  1,890 files, in `aces-2.1/<input>/`.
- An index of every file with its official color space, display and view names, its checksum and
  its measured error against the live transform: `index.md` to read, `index.json` for programs.
- `SHA256SUMS`, the checksum of every file.

A baked LUT is an approximation of the transform it comes from. The index says how close each
file is, and [docs/ACCURACY.md](docs/ACCURACY.md) how that is measured. The Un-tone-mapped and
Video (colorimetric) views are much less exact than the ACES 2.0 views.

## How the files are made

One script, `build.py`, bakes every file with OpenColorIO's Python library, from pinned versions
of OpenColorIO and of the ACES config. A GitHub workflow runs that script, so the files can be
built and rebuilt on GitHub with no local machine, and anyone can run the same script
([docs/BUILDING.md](docs/BUILDING.md)). The committed files are the ones Linux x86-64 bakes;
other platforms give slightly different numbers ([docs/PLATFORMS.md](docs/PLATFORMS.md)).

## Licence

The code and the LUT files are under the [BSD 3-Clause License](LICENSE). [`NOTICE`](NOTICE)
names the works the files are baked from, and [`THIRD_PARTY.md`](THIRD_PARTY.md) records each
with its version and licence.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md).
