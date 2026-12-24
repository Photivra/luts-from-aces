# luts-from-aces

Ready-made LUT files baked from the official OpenColorIO (OCIO) Studio config for ACES, for
people who want a LUT file without setting up OCIO, together with the code that makes them.

**Status: in development.** The repository does not hold LUT files yet. The plan is in
[Photivra/apps#484](https://github.com/Photivra/apps/issues/484).

**Not an official ACES product.** This is not an official ACES, Academy of Motion Picture Arts
and Sciences or Academy Software Foundation product, and it is not endorsed by them. "ACES" names
the source of the color transforms.

## What it will hold

- Every camera log input in the config (15) to every display and view in the config (42).
- Each as a `.cube` file at 33 points, a `.cube` file at 65 points, and a CLF file at 65 points.
- An index of every file with its official color space, display and view names, and its measured
  error against the live ACES transform.
- Checksums of every file.

A baked LUT is an approximation of the transform it comes from. The index will say how close
each file is.

## How the files are made

One script bakes every file with OCIO's Python library, from pinned versions of OCIO and of the
ACES config. A GitHub workflow runs that script, so the files can be built and rebuilt on GitHub
with no local machine, and anyone can run the same script to get the same files.

## Licence

The code and the LUT files are under the [BSD 3-Clause License](LICENSE). [`NOTICE`](NOTICE)
names the works the files are baked from, and [`THIRD_PARTY.md`](THIRD_PARTY.md) records each
with its version and licence.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md).
