# luts-from-aces

Ready-made LUT files baked from the official OpenColorIO (OCIO) Studio config for ACES, for
people who want a LUT file without setting up OCIO, together with the code that makes them.

The files are in [`aces-2.1/`](aces-2.1), listed in [`index.md`](index.md). Each release has
one ZIP per camera log input ([docs/RELEASING.md](docs/RELEASING.md)).

**Not an official ACES product.** This is not an official ACES, Academy of Motion Picture Arts
and Sciences or Academy Software Foundation product, and it is not endorsed by them. "ACES" names
the source of the color transforms.

## What it holds

For each of the 15 camera log inputs in the config, in `aces-2.1/<input>/`:

- **The 24 ACES 2.0 views** of the config's displays, each as a baked table: a `.cube` file at
  33 points, a `.cube` file at 65 points, and a CLF file at 65 points.
- **16 views without tone mapping** (Un-tone-mapped and Video (colorimetric)), each as one CLF
  file that holds the transform's own steps instead of a table. There is no `.cube` for these:
  a table follows them badly.

That is 1,320 files. Not included: the two views without tone mapping of the Rec.2100-HLG
display, which cannot be written as CLF, and the config's "Raw" view.

Beside the files: an index of every file with its official color space, display and view names,
its checksum and its measured error ([`index.md`](index.md) to read, [`index.json`](index.json)
for programs), and [`SHA256SUMS`](SHA256SUMS).

## How accurate the files are

A baked table is an approximation of the transform it comes from. Before you rely on a file,
read [docs/ACCURACY.md](docs/ACCURACY.md). In short, measured against OpenColorIO's live
transform in 10-bit code values (4 code values are one step of an 8-bit picture):

- **Use the 65-point file** when accuracy matters. It is two to three times closer than the
  33-point file.
- **Greys and ordinary colors are close.** At 65 points the typical file is within 3 code
  values for 99% of ordinary test colors, and no file is more than 5.8 off on greys.
- **Very saturated colors are the weak spot.** For pure primaries and secondaries, the typical
  65-point file has 5% of colors more than 10 code values off, and the worst file 26%. At 33
  points: 13% and 46%.
- **Read `.cube` files with tetrahedral interpolation** where the program lets you choose.
  Trilinear is less exact, most of all on greys.
- **The direct CLF files** are within 0.003 code values on ordinary colors.

No file has been tested in an editing application yet; every figure comes from OpenColorIO
reading the file.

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
