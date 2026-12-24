# Changelog

This project follows [Semantic Versioning](https://semver.org). MAJOR: an existing file's
values, name or path change. MINOR: files are added. PATCH: fixes that leave every table value
unchanged.

## Unreleased

## 1.0.0

The first release.

- LUT files from the OpenColorIO config `studio-config-v5.0.0_aces-v2.1_ocio-v2.6` with
  OpenColorIO 2.6.0, for 15 camera log inputs, 1,320 files in `aces-2.1/<input>/`:
  - the 24 ACES 2.0 display and view pairs as baked tables: `.cube` at 33 points, `.cube` at 65
    points and CLF at 65 points. The CLF tables ask for tetrahedral interpolation;
  - 16 display and view pairs without tone mapping (Un-tone-mapped and Video (colorimetric)) as
    one direct CLF each, which holds the transform's own steps instead of a table.
- Not included: the two views without tone mapping of the Rec.2100-HLG display, which cannot be
  written as CLF.
- `index.json`, `index.md` and each folder's `README.md`: every file with its official color
  space, display and view names, its SHA-256 and its measured error on four sets of test colors
  (typical, saturated, greys, the whole cube), for a `.cube` with tetrahedral and with trilinear
  interpolation. `SHA256SUMS`.
- Accuracy, in 10-bit code values against OpenColorIO's live transform (`docs/ACCURACY.md`): at
  65 points the typical file is within 3.0 for 99% of typical colors and within 0.9 on greys;
  for pure saturated colors 5% are more than 10 off in the typical file and 26% in the worst.
  A 33-point file is two to three times less exact. The direct CLF files are within 0.003 on
  typical colors.
- `build.py` and `luts.toml` make the files; `verify.py` checks them against the indexes and
  against a fresh bake. The build workflow runs both on GitHub.
- The upstream workflow checks weekly for a newer OpenColorIO; the release workflow makes one
  ZIP per input folder.
