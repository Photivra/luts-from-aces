# Third-party material

Every third-party item this repository uses, with its version, licence, source and use. Nothing
else is bundled. The licence texts are in [`licenses/`](licenses/), and [`NOTICE`](NOTICE) names
each work.

| Item | Version | Licence | Source | Use |
| --- | --- | --- | --- | --- |
| OpenColorIO | 2.6.0 (pinned in `requirements.txt`) | BSD-3-Clause | [OpenColorIO](https://github.com/AcademySoftwareFoundation/OpenColorIO), installed from PyPI as `opencolorio` | The library that bakes the LUT files. Not redistributed here. |
| OpenColorIO Studio config for ACES | `studio-config-v5.0.0_aces-v2.1_ocio-v2.6`, built into OpenColorIO 2.6.0 | BSD-3-Clause | [OpenColorIO-Config-ACES](https://github.com/AcademySoftwareFoundation/OpenColorIO-Config-ACES) | The color spaces, displays and views the LUT files are baked from. |
| Academy Color Encoding System (ACES) | 2.1, as implemented in the config above | Apache-2.0 | [aces-core](https://github.com/aces-aswf/aces-core) | The transforms the config implements. |
| NumPy | 2.5.5 (pinned in `requirements.txt`) | `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0`, as the package states; not redistributed here | PyPI, `numpy` | Measuring each LUT's error. Not redistributed here. |
| pytest, pytest-cov and their dependencies | pinned in `requirements-dev.txt` | Not reviewed; development tools, not redistributed | PyPI | Running the tests. |

## How the licence texts were obtained

- `licenses/OpenColorIO-BSD-3-Clause.txt` is the `LICENSE` file of OpenColorIO's `main` branch,
  read on 2026-12-24. It is identical to the `LICENSE` file of OpenColorIO-Config-ACES and to
  the licence file inside the `opencolorio` 2.6.0 package from PyPI.
- `licenses/ACES-Apache-2.0.txt` is the `LICENSE` file of aces-core's `main` branch, read on
  2026-12-24. That repository has no `NOTICE` file.

A pull request that changes a pinned version updates this file in the same change.
