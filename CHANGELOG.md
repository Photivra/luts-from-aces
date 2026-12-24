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
