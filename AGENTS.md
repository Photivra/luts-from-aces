# AGENTS.md

luts-from-aces is a public repository of ready-made LUT files baked from the official
OpenColorIO (OCIO) Studio config for ACES, together with the code that makes them. Licence:
BSD-3-Clause, code and LUT files. It is not an official ACES, Academy or Academy Software
Foundation product; never say or imply otherwise, and never use the ACES logo.

## Rules

1. **Evidence-based.** Back every change and claim with evidence: OCIO or ACES documentation, a
   test, or a measurement. Label anything untested as untested. Never state an unmeasured size,
   accuracy or speed as fact.
2. **One build path.** `build.py` is the only thing that makes a LUT file. The GitHub workflows
   and a person at home run the same script with the same pinned inputs. Never edit a LUT file,
   `index.json`, `index.md`, `llms.txt` or `SHA256SUMS` by hand.
3. **Built on GitHub.** Building and rebuilding the files must be possible in GitHub Actions on
   GitHub-hosted runners, with no local machine.
4. **Pinned inputs.** `requirements.txt` pins every package with hashes, `luts.toml` names the
   OCIO config by its full built-in name, and workflows pin the runner image, the Python version
   and every action by commit SHA. Nothing says "latest".
5. **Repeatable files.** No date, machine name, user name or path goes into a generated file.
6. **The files are approximations, and say so.** A baked LUT approximates the ACES transform. The
   README and the index give each file's measured error. Never call a file exact.
7. **Licences.** Keep every upstream notice. Record third-party material in `THIRD_PARTY.md`, and
   update it in the pull request that changes a pinned version.
8. **The maintainer approves releases.** Never create a tag or a release, or publish an asset,
   without the maintainer's explicit approval for that release.
9. **No personal data and no private deployments.** Never commit home-directory paths, e-mail
   addresses or other personal details, or the host names of private test deployments, in
   files, commits, issues or pull requests. `tools/check_repo.py` checks the files.
10. **A bug found is fixed.** Report it with a reproduction and fix it with a test that fails
    without the fix.

## Tests

New and changed code is covered 100%, lines and branches, by unit tests (pytest). Use a
functional test, one that runs the real OCIO baker, only where a unit test can't check the
behaviour, and say why in the pull request. Generated LUT files, documentation and licence texts
need no coverage. When a run fails on a bug in a test, fix the test and rerun only the fixed
tests and those that never ran; a failing test is fixed, never rerun unchanged.

## Commands

```sh
python -m pip install --require-hashes -r requirements-dev.txt   # also installs requirements.txt's pins
python -m pytest                 # unit tests with the 100% coverage gate
python tools/check_repo.py       # repository checks
python build.py --input apple-log   # bake one input folder (docs/BUILDING.md)
python verify.py                 # the committed files against the indexes
python tools/check_upstream.py   # newer OpenColorIO on PyPI? (exit 10 if so)
python tools/release_notes.py 1.0.0   # is this version ready to release?
```

## Pull requests

Work on a branch and open a pull request into `main`; merge when CI is green. Sign off commits
(`git commit -s`). The project accepts no outside code contributions (`CONTRIBUTING.md`). Keep
public text professional and plain: what changed, why, and the evidence. Refer to the project's
owner as "the maintainer".
