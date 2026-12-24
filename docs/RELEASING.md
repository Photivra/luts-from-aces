# Releasing

The maintainer approves and starts every release. An agent never creates a tag or a release and
never starts the release workflow.

## Versions

[Semantic Versioning](https://semver.org). MAJOR: an existing file's values, name or path
change. MINOR: files are added. PATCH: fixes that leave every table value unchanged (headers,
indexes, documents). The version is `version` in `luts.toml`; it is written into every file's
header, so a new version rewrites the headers of all files.

## Steps

1. A pull request sets `version` in `luts.toml`, moves the "Unreleased" entries of
   `CHANGELOG.md` under a `## <version>` heading, and carries the files the build workflow
   regenerated on its branch.
2. After it merges, the maintainer starts the **release** workflow on `main` with that version.
   The workflow checks that the version is `luts.toml`'s and has a changelog section, checks
   every committed file against the indexes, makes one ZIP per input folder, and creates the
   tag `v<version>` and the GitHub release with the ZIPs, `SHA256SUMS`, `index.json`, `LICENSE`
   and `NOTICE`.

## Using a file in an app

Copy the file from a tagged release into the app's repository, with its SHA-256 from
`SHA256SUMS` recorded beside it, and keep the notice the file's licence requires (`NOTICE`).
Nothing is downloaded when the app is built.

## New OpenColorIO releases

The **upstream** workflow checks PyPI weekly and opens an issue when OpenColorIO has a newer
release than the pinned one. Taking it changes the values of existing files, which is a MAJOR
version.
