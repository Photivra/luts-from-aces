# Changelog

This project follows [Semantic Versioning](https://semver.org). MAJOR: an existing file's
values, name or path change. MINOR: files are added. PATCH: fixes that leave every table value
unchanged.

## Unreleased

## 1.1.0

More files, a fuller accuracy measurement, and documents that say where the files are weak.

- Added: 240 direct CLF files for 16 display and view pairs without tone mapping (Un-tone-mapped
  and Video (colorimetric)). Each holds the transform's own steps instead of a table. 1,320
  files in all. Not included: the two such views of the Rec.2100-HLG display, which cannot be
  written as CLF.
- Changed: the CLF table files ask for tetrahedral interpolation. Their table values are
  unchanged. OpenColorIO read 1.0.0's CLF tables with trilinear interpolation, which is less
  exact.
- Changed: the file headers no longer name the library's version, so a release that changes no
  table leaves the files as they are. The indexes name the version.
- Changed: every file is measured on four sets of test colors (typical, saturated, greys, the
  whole cube), a `.cube` with tetrahedral and with trilinear interpolation. The indexes and the
  folder `README.md` files give the figures.
- Corrected: 1.0.0's documents gave the mean error on one set of colors that held few saturated
  ones, which understated the error on saturated colors. `docs/ACCURACY.md` and the README now
  say, in 10-bit code values against OpenColorIO's live transform: at 65 points the typical file
  is within 3.0 for 99% of typical colors and within 0.9 on greys; of pure saturated colors, 5%
  are more than 10 off in the typical file and 26% in the worst. A 33-point file is two to
  three times less exact. The direct CLF files are within 0.003 on typical colors.

## 1.0.0

The first release.

- LUT files baked from the OpenColorIO config `studio-config-v5.0.0_aces-v2.1_ocio-v2.6` with
  OpenColorIO 2.6.0: 15 camera log inputs to the 24 ACES 2.0 display and view pairs, each as
  `.cube` at 33 points, `.cube` at 65 points and CLF at 65 points. 1,080 files in
  `aces-2.1/<input>/`.
- `index.json`, `index.md` and each folder's `README.md`: every file with its official color
  space, display and view names, its SHA-256 and its measured error. `SHA256SUMS`.
- Largest mean error against OpenColorIO's live transform, in 10-bit code values: 2.51 at 33
  points and 1.06 at 65 points (`docs/ACCURACY.md`).
- Not included: the config's Un-tone-mapped and Video (colorimetric) views, which a cube follows
  much less closely.
- `build.py` and `luts.toml` make the files; `verify.py` checks them against the indexes and
  against a fresh bake. The build workflow runs both on GitHub.
- The upstream workflow checks weekly for a newer OpenColorIO; the release workflow makes one
  ZIP per input folder.
