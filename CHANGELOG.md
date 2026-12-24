# Changelog

This project follows [Semantic Versioning](https://semver.org). MAJOR: an existing file's
values, name or path change. MINOR: files are added. PATCH: fixes that leave every table value
unchanged.

## Unreleased

- Repository base: licence, notices, third-party record, agent rules and repository checks.
- `build.py` and `luts.toml`: bake every camera log input to every display and view as `.cube`
  (33 and 65 points) and CLF (65 points), measure each file and write the indexes.
- `verify.py`: check the committed files against the indexes and against a fresh bake.
- The build workflow: verify or regenerate the files on GitHub.
- The LUT files: 15 camera log inputs to the 24 ACES 2.0 display and view pairs, 1,080 files,
  baked on GitHub.
- The upstream workflow (weekly check for a newer OpenColorIO) and the release workflow.
