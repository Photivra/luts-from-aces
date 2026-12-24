# Accuracy

Read this before you rely on a file. It says how close the files are to the transforms they come
from, where they are weakest, how that was measured, and what was not measured. The numbers for
each file are in its folder's `README.md` and in `index.json`.

All errors are in **10-bit code values**: a difference of 1/1023 of the output range is 1.0, and
4 code values are one step of an 8-bit picture. A color's error is the error of its worst
channel.

## In short

- **Choose the 65-point file** when accuracy matters. It is two to three times closer than the
  33-point file.
- **Greys and ordinary colors are close.** At 65 points no file is more than 5.8 code values off
  anywhere on the grey axis, and the typical file is within 3 code values for 99% of ordinary
  colors.
- **Very saturated colors are the weak spot of every table file.** For pure red, green, blue,
  yellow, cyan and magenta, the typical 65-point file has 5% of colors more than 10 code values
  off, and the worst file 26%. At 33 points: 13% and 46%.
- **Tetrahedral interpolation matters.** A `.cube` read with trilinear interpolation is less
  exact, most of all on greys. The CLF table files ask for tetrahedral themselves.
- **The direct CLF files are not tables** and are within 0.003 code values on ordinary colors.
- A baked table is an approximation. No file is exact.

## The two kinds of file

**Baked tables** (`_33.cube`, `_65.cube`, `_65.clf`), for the 24 ACES 2.0 views. The file holds
the transform's result at 33 or 65 points along each axis, and the program that reads it
interpolates between them. At the points themselves the files agree with OpenColorIO to within
0.007 code values (one file checked), so the error comes from interpolating between points. A
bigger table is the only thing that lowers it. The 65-point `.cube` and the 65-point CLF hold
the same table.

**Direct CLF files** (no size in the name), for 16 views without tone mapping (Un-tone-mapped
and Video (colorimetric)). These views are a matrix and curves, which CLF can hold as they are,
so the file holds the transform's own steps and no 3D table. A table follows these views badly:
measured once, a 65-point table had a mean error of up to 17.8 code values, mostly in the
shadows, which is why they are not offered as `.cube`.

Not offered at all: the two views without tone mapping of the Rec.2100-HLG display. OpenColorIO
cannot write one of their steps as CLF.

## How the error is measured

`build.py` measures every file right after it writes it. It reads the file back from disk with
OpenColorIO and compares the result with OpenColorIO's live transform on four sets of test
colors, made with a fixed seed:

| Set | What it is | Why |
| --- | --- | --- |
| `typical` | 200,000 random scene-linear Rec.709 colors, from 7 stops under to 5 stops over 18% grey | Stands in for ordinary footage. Few of these colors are very saturated. |
| `saturated` | 20,000 pure Rec.709 primaries and secondaries over the same exposure range | The colors a table follows worst. Real examples: colored LED light, signs, graphics. |
| `greys` | 4,096 equal code values from 0 to 1 | The whole grey axis of the file, below the camera's black and above its clipping included. |
| `cube` | 100,000 random code values over the whole input cube | Every input a file can be given. Most of these no camera records. |

A `.cube` is measured twice, with tetrahedral and with trilinear interpolation, because the
program that reads it chooses. A CLF is measured as it is written.

For each set the index records `mean` (over all channel values), `p99` (the 99th percentile of
the colors' errors), `max`, and `over4` and `over10` (the percentage of colors more than 4 and
more than 10 code values off).

The build fails when a file's mean error on the typical set is over the limit in `luts.toml`.
The limits are a regression guard, set just above the largest measured value; they are not a
quality promise.

## What was measured

All 1,320 files, on Linux x86-64 with OpenColorIO 2.6.0, on 2026-12-24. Each cell gives the
typical file (the median of the files) and the worst file.

### Baked tables, 65 points (360 `.cube` and 360 CLF files)

| Set | Read | Mean | 99% of colors within | Largest | Over 4 | Over 10 |
| --- | --- | --- | --- | --- | --- | --- |
| Typical | tetrahedral | 0.28, worst 1.06 | 3.0, worst 10.8 | 53, worst 199 | 0.35%, worst 11.9% | 0.03%, worst 1.2% |
| Typical | trilinear | 0.40, worst 1.46 | 4.1, worst 15.1 | 60, worst 195 | 1.1%, worst 21.0% | 0.06%, worst 2.3% |
| Saturated | tetrahedral | 1.65, worst 5.27 | 43, worst 137 | 69, worst 164 | 14.7%, worst 52.5% | 5.1%, worst 26.2% |
| Saturated | trilinear | 2.22, worst 6.13 | 52, worst 137 | 91, worst 194 | 20.0%, worst 61.3% | 7.6%, worst 31.8% |
| Greys | tetrahedral | 0.05, worst 0.25 | 0.6, worst 1.9 | 0.9, worst 5.8 | 0%, worst 0.4% | 0% |
| Greys | trilinear | 0.12, worst 0.38 | 1.1, worst 5.4 | 1.5, worst 8.1 | 0%, worst 2.2% | 0% |
| Whole cube | tetrahedral | 0.55, worst 3.84 | 27, worst 224 | 199, worst 685 | 5.8%, worst 18.0% | 2.7%, worst 10.4% |
| Whole cube | trilinear | 0.69, worst 4.28 | 31, worst 226 | 223, worst 700 | 7.5%, worst 22.5% | 3.4%, worst 13.2% |

The CLF table files give the tetrahedral rows.

### Baked tables, 33 points (360 `.cube` files)

| Set | Read | Mean | 99% of colors within | Largest | Over 4 | Over 10 |
| --- | --- | --- | --- | --- | --- | --- |
| Typical | tetrahedral | 0.83, worst 2.51 | 7.5, worst 27.5 | 88, worst 282 | 4.8%, worst 40.2% | 0.4%, worst 7.8% |
| Typical | trilinear | 1.18, worst 3.23 | 10.4, worst 41.0 | 106, worst 287 | 11.2%, worst 55.2% | 1.1%, worst 19.5% |
| Saturated | tetrahedral | 3.45, worst 9.28 | 71, worst 265 | 110, worst 340 | 33.0%, worst 71.5% | 13.1%, worst 45.7% |
| Saturated | trilinear | 4.64, worst 11.41 | 89, worst 271 | 140, worst 372 | 43.2%, worst 79.6% | 17.5%, worst 54.3% |
| Greys | tetrahedral | 0.18, worst 0.98 | 1.4, worst 6.3 | 1.7, worst 7.5 | 0%, worst 2.1% | 0% |
| Greys | trilinear | 0.36, worst 1.03 | 3.3, worst 17.6 | 3.9, worst 19.9 | 0%, worst 16.8% | 0%, worst 3.7% |
| Whole cube | tetrahedral | 1.65, worst 8.41 | 61, worst 300 | 306, worst 965 | 15.4%, worst 44.4% | 7.7%, worst 23.6% |
| Whole cube | trilinear | 2.05, worst 9.34 | 66, worst 308 | 332, worst 976 | 19.9%, worst 50.7% | 9.9%, worst 29.1% |

### Direct CLF files (240 files)

| Set | Mean | Largest | Over 4 |
| --- | --- | --- | --- |
| Typical | 0.000 | 0.003 | 0% |
| Saturated | 0.000, worst 0.001 | 2.0 | 0% |
| Greys | 0.000 | 0.001 | 0% |
| Whole cube | 0.000 | 0.007 | 0% |

The error of 2.0 is on a few saturated colors whose output is close to zero, where 32-bit
arithmetic rounds differently between the file and the live transform.

## Where the table files are weak

- **Saturated colors.** The largest errors are on colors near the limit of the output's color
  range, at ordinary exposures, not in the shadows and not at the edges of the table. Which
  view matters: at 65 points the share of pure primaries and secondaries more than 10 code
  values off is, in the worst file, 26% for the HDR P3-D65 views, 23% for SDR Rec.709, 16% for
  SDR P3-D65 and about 4% or less for the HDR Rec.2020 views.
- **Greys from Apple Log and Apple Log 2.** Their files have the largest grey errors: up to 5.8
  code values at 65 points and 7.5 at 33 points. A review found that they lift deep black by 3 to 5 code values. The other inputs stay within 3.1 on
  greys at 65 points.
- **Trilinear interpolation.** Compared with tetrahedral, the mean error on typical colors is
  about 1.4 times larger, and greys are up to 8.1 code values off at 65 points and 19.9 at 33
  points. Use tetrahedral where the program lets you choose.
- **Inputs no camera records.** Over the whole input cube the errors are several times larger
  than on typical colors.

## What was not measured

- **Any application.** Every figure comes from OpenColorIO reading the file. No file has been
  opened in DaVinci Resolve, Premiere, Final Cut, Nuke, a camera or a monitor, and no GPU path
  was measured. Other readers of the direct CLF files may differ.
- **Colors outside Rec.709** in the typical and saturated sets, and exposures more than 5 stops
  over grey.
- **How visible an error is.** A 10-bit code value is not an equal visual step on every output.
  On the PQ outputs in particular it is not comparable with a code value of an SDR output.
- **Values above 1.0.** Some outputs go above 1.0: the Display P3 HDR view reaches about 2.7,
  and the direct files of SDR displays reach about 2.1 on the test colors. A pipeline that
  clamps to 0 to 1 cuts these off.

## An independent check

A separate review measured the table files again and confirmed the figures. The sets of
saturated colors, greys and the whole cube, the trilinear figures and the share of colors over
a threshold were added because of that review.
