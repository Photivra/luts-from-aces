# Changelog

This project follows [Semantic Versioning](https://semver.org). MAJOR: an existing file's
values, name or path change. MINOR: files are added. PATCH: fixes that leave every table value
unchanged.

## Unreleased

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
