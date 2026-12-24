# Platforms

The committed files are the ones OpenColorIO 2.6.0 bakes on **Linux x86-64**, on the
`ubuntu-24.04` GitHub runner image that `.github/workflows/build.yml` pins. That is the
reference platform.

## What was measured

On 2026-12-24 the same five bakes were run on GitHub-hosted runners and compared with the Linux
x86-64 result (four 33- and 65-point `.cube` files and one CLF file).

| Runner | Same bytes as Linux x86-64 | Largest difference in a table value |
| --- | --- | --- |
| `ubuntu-24.04` (x86-64) | yes | 0 |
| `ubuntu-24.04-arm` | no | 0.0016430 |
| `macos-15` (Apple silicon) | no | 0.0016430 |
| `macos-15-intel` | no | 0.0005470 |
| `windows-2025` | no | 0.0005470 |

- A bake on Linux x86-64 repeats byte for byte, on GitHub's runner and on another x86-64
  machine with a different processor.
- Every other platform gives slightly different numbers, and each differs from the others. The
  largest difference, 0.0016430, is 1.7 ten-bit code values in one table entry; between 3% and
  66% of the values of a file differ at all.
- Turning OpenColorIO's optimizations off (`OCIO_OPTIMIZATION_FLAGS=0`) changes the bytes too,
  and does not make the platforms agree.

Only these five bakes were compared on other platforms, not all 1,890 files.

## Checking the files on another platform

`python verify.py --rebuild` asks for equal bytes, so it passes on Linux x86-64 only. Elsewhere,
give it a tolerance: every number may then differ by up to that much, and everything that is not
a number must still be equal.

```sh
python verify.py --rebuild --tolerance 0.005
```

0.005 is about three times the largest difference measured above. It has not been run over the
whole set on another platform.
