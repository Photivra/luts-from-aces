# Accuracy

A baked LUT is an approximation of the transform it comes from. This page says how the error of
each file is measured and what was measured. The numbers for every file are in the folder's
`README.md` and in `index.json`.

## How the error is measured

`build.py` measures every file right after it writes it:

1. It makes 200,000 test colors with a fixed seed: scene-linear Rec.709 colors from 7 stops under
   to 5 stops over 18% grey, encoded to the camera log format and clipped to 0 to 1.
2. It sends them through OpenColorIO's live transform (the reference) and through the file, read
   back from disk and applied with tetrahedral interpolation.
3. It records the absolute difference per channel in 10-bit code values (a difference of 1/1023
   is 1.0): the mean, the 99th percentile and the largest.

The settings are in `luts.toml` under `[sampling]`. The build fails when a file's mean error is
over the limit in `luts.toml`. The limits are a regression guard, set just above the largest
measured value; they are not a quality promise.

What is not measured: colors outside the test set (for example colors more saturated than
Rec.709 allows, or more than 5 stops over grey), trilinear interpolation, which is less exact
than tetrahedral, and how any particular application reads the file.

## What was measured

All 1,890 files, on Linux x86-64 with OpenColorIO 2.6.0, on 2026-12-24. Errors in 10-bit code
values.

| Views | Size | Files | Largest mean | Largest 99th percentile | Largest single error |
| --- | --- | --- | --- | --- | --- |
| ACES 2.0 (tone-mapped) | 33 | 360 | 2.51 | 16.00 | 281.70 |
| ACES 2.0 (tone-mapped) | 65 | 720 | 1.06 | 7.14 | 198.72 |
| Un-tone-mapped, Video (colorimetric) | 33 | 270 | 29.04 | 96.89 | 522.43 |
| Un-tone-mapped, Video (colorimetric) | 65 | 540 | 17.82 | 75.67 | 400.05 |

The 65-point rows count the `.cube` and the CLF file of each pair; the two agree to within 0.001.

- **ACES 2.0 views.** The typical file is within about 1 code value at 33 points and 0.4 at 65
  points (over all files of every view, the median of the mean errors is 1.16 and 0.38). A few test colors per
  file are far off: the largest single errors sit at the edges of the cube.
- **Un-tone-mapped and Video (colorimetric) views.** These are much less exact, mostly in the
  shadows: without tone mapping the output rises steeply near black, and a camera log format
  packs the shadows into few points of the cube. CanonLog3 CinemaGamut D55 is the worst input
  (mean 17.82 at 65 points); the others are between 2.25 (Apple Log) and 7.02 (ARRI LogC4) at
  65 points. Check the file's own numbers before using one of these.

## Table kinds

Every `.cube` file holds a 3D table (`LUT_3D_SIZE`). Two outputs of Apple Log, the Rec.2100-PQ
display's Un-tone-mapped and Video (colorimetric) views, work on each channel alone, and for
those OpenColorIO writes the CLF file as a 1D table.
