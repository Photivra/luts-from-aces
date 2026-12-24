# Building and checking the files

`build.py` is the only thing that makes a LUT file. `luts.toml` says what it makes: the
OpenColorIO config, the inputs, the outputs, the file kinds, and how the error is measured.

## On GitHub

The **build** workflow (`.github/workflows/build.yml`) is started by hand and has two modes.

- **verify** bakes every file again, one job per input, and compares it with the committed file
  byte for byte. It then checks every committed file against the indexes.
- **regenerate** bakes every file, one job per input, then one job pushes the files to the branch
  the workflow was started on, one commit per input folder in turn, then the indexes. It refuses to run on `main`: start it on a
  work branch and open a pull request.

Each job checks out only its own input folder, because the whole set is about 7 GB.

## On your own machine

Python 3.13 and the pinned packages:

```sh
python -m pip install --require-hashes -r requirements.txt
python build.py                      # every file and the indexes (about 7 GB)
python build.py --input apple-log    # one input folder
python build.py --index              # only the root indexes, from the folders' index.json files
python verify.py                     # the committed files against the indexes
python verify.py --rebuild           # and against a fresh bake (Linux x86-64: equal bytes)
```

On macOS, Windows or Linux ARM a fresh bake differs slightly from the committed files; see
[PLATFORMS.md](PLATFORMS.md).

## Changing what is built

Edit `luts.toml`, then run the build workflow in regenerate mode on the branch. An input or
output gets a short name of lowercase letters, digits and hyphens; the official names must be
the config's own. A test fails when `luts.toml` no longer lists every camera log input and every
display and view of the config, as an output or as a held output.
