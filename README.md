# CPA-CECOVI-Pore-Analysis

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25607573.svg)](https://doi.org/10.5281/zenodo.25607573)

An open-source Python workflow for pore characterization in pervious concrete using X-ray computed tomography (XCT).

[Install and run CPA](#installation) · [Analyze a stack](#analyze-a-stack) · [Verify the installation](#verify-the-installation)

## Citation

Please cite the version you used. For v1.1.1, use the following reference.

Fogliatti, F., & Carrasco, M. F. (2026). *CPA – CECOVI Pore Analysis* (v1.1.1) [Software]. Zenodo. [https://doi.org/10.5281/zenodo.25607574](https://doi.org/10.5281/zenodo.25607574)

## 🔬 Overview

CPA-CECOVI-Pore-Analysis is a modular software tool designed to analyze pore structures from XCT image stacks. It provides a reproducible and transparent workflow for segmenting pores, reconstructing 3D connectivity, and extracting quantitative metrics.

The software is particularly suited for pervious concrete analysis but can be extended to other porous materials.



## ⚙️ Features

- Image preprocessing (ROI cropping and circular masking)
- Manual thresholding in the desktop application (Otsu is available through the Python backend)
- Optional smoothing (median + Gaussian)
- 2D pore labeling per slice
- 3D pore connectivity reconstruction using graphs
- Classification of:
  - Connected (external) pores
  - Internal (isolated) pores
- Export:
  - CSV (per-image metrics and internal 3D component volumes)
  - STL (3D pore geometry)

## Code layout

`main.py` builds the desktop interface, reads the controls and calls the functions in `backend_poros/`. The backend can also run without Tkinter.

| Module | Responsibility |
| --- | --- |
| `configuration.py` | Form defaults and conversion to the configuration objects in `models.py` |
| `image_processing.py` | Image loading, cropping, circular masks, grayscale conversion, filtering and thresholding |
| `preview.py` | Original, masked and binary images and intensity samples for the histogram |
| `results.py` | Analysis summary, slice selection and pore size distributions |
| `charts.py` | Shared histogram rendering for the window and exported figures |
| `export.py` | Saving images, charts, CSV tables and STL meshes |

For compatibility, the preview displays pixels at or below the manual threshold as pores. The analysis counts only pixels strictly below it.

## Inspecting a slice

After **Run Analysis**, open **Image Analysis** below **Export STL**. Drag the slider or enter a height in millimetres and press Enter. The first slice starts at zero. For a stack of N images with spacing Δz, the displayed height is N × Δz. A boundary selects the slice that starts there, and the top of the sample selects the last image.

Switch between **Original** and **Binarized** to see the source image or the analyzed region with pores colored by 3D connectivity. The binarized view uses the stored segmentation for the current slice.

**Open** (blue) includes pores connected to the exterior through any slice. **Closed** (orange) includes the remaining pores. Both groups are stacked by default. The checkboxes filter the binarized image, chart and summary statistics together. Hidden pores and solid material appear black. The original image stays unchanged. Hover over a size interval for the exact counts.

**Area** shows the pixel count multiplied by the squared pixel size in mm². **Diameter** shows the equivalent circular diameter in mm, calculated as 2√(area / π). Size intervals are logarithmic and stay fixed across slices. The count axis is linear so each bar segment is proportional to its pore count.

### Exporting the current slice

**Export Image** saves the current RGB view as PNG or TIFF at its full pixel dimensions. **Original** uses the complete displayed image. **Binarized** saves the analyzed region with the active colors and filters.

**Export Chart** saves the current area or diameter histogram as a 300 dpi PNG or TIFF with a white background. The legend shows the color and pore count of each checked group. The chart also identifies the source file, slice number and selected height. Select at least one group to enable the button.

Choose a table format next to **Export CSV**. Both formats use the applied height, slice interval, scale and selected connectivity groups. Files use UTF-8, semicolon separators and decimal points.

- **Individual pores** writes one row per visible 2D pore with its global ID, connectivity, pixel count, area in mm² and equivalent diameter in mm. A selection with no pores produces only the column headers.
- **Histogram** writes one row per size interval for the selected metric. Rows include counts by group, the bin total and the filtered slice's count, mean and maximum. A blank group count means the group was hidden. Zero means it was visible and empty. Intervals include the lower bound, with the final interval also including its upper bound.

## 🧠 How it works (high level)

The pipeline follows these steps:

1. **Segmentation**
   - Each XCT slice is processed and pores are identified
   - Implemented in: `segmentation.py` 

2. **Overlap detection**
   - Pores are linked across consecutive slices
   - Implemented in: `overlaps.py` 

3. **3D graph construction**
   - Connectivity is represented as a graph
   - Implemented in: `graph_3d.py` 

4. **Pore classification**
   - External vs internal pores are identified
   - Implemented in: `pores3d.py` 

5. **Analysis**
   - Per-image metrics and volumetric properties
   - Implemented in: `analysis_2d.py` 

6. **Pipeline execution**
   - Full workflow orchestration
   - Implemented in: `pipeline.py` 

## Contributing and support

See the [contribution guide](CONTRIBUTING.md) to ask for help, report a problem,
suggest a feature or submit a pull request.

## Installation

Choose the Windows executable for desktop use or install from source to run the
tests, use the Python backend or modify the application. The tested configuration
is 64-bit Windows with Python 3.13. The desktop interface requires a graphical session.

### Windows executable

1. Open [GitHub Releases](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/releases/latest).
   Under **Assets**, download the file ending in `-Windows-x64.exe` and
   `SHA256SUMS.txt` from the same release into one folder.
2. To verify the download, open PowerShell in that folder. For
   [v1.1.1](https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/releases/tag/v1.1.1),
   run the following commands. Adjust the filename for a different release.

   ```powershell
   Get-FileHash .\CPA-v1.1.1-Windows-x64.exe -Algorithm SHA256
   Get-Content .\SHA256SUMS.txt
   ```

   The two SHA-256 values should match, ignoring letter case. If they differ,
   download both files again before running the executable.
3. Double-click the executable. The **Pore Analysis** window should open.
   This distribution includes Python and the application dependencies.

### From source on Windows

Install [Git](https://git-scm.com/downloads/win) and
[64-bit Python 3.13](https://www.python.org/downloads/windows/) with the Python
launcher, pip and Tcl/Tk support. In PowerShell, start in a writable folder.

```powershell
git clone --depth 1 https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis.git
Set-Location CPA-CECOVI-Pore-Analysis
```

This downloads the current default branch. To reproduce the archived release,
use `git clone --branch v1.1.1 --depth 1 https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis.git`
in place of the clone command above.

From the project root (the folder containing `main.py`), create an isolated
environment and install the dependencies pinned in [requirements.txt](requirements.txt).
Run each command only after the previous one succeeds.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
```

The last command should report `No broken requirements found.` The dependencies
include NumPy, SciPy, OpenCV and scikit-image for image processing, NetworkX for
connectivity, trimesh for mesh export, and CustomTkinter, Pillow and Matplotlib
for the interface and plots.

Start CPA with the following command. Use it again from the project root in
future sessions. Calling the environment's Python directly avoids a separate
activation step.

```powershell
.\.venv\Scripts\python.exe main.py
```

## Analyze a stack

1. In **Pore Analysis**, click **Select Files** and select all slices of one
   sample together. Use equally sized, aligned slices in one folder. CPA sorts
   filenames alphabetically, so use names such as `slice_001.tif`,
   `slice_002.tif` and `slice_010.tif`. The first and last slices define the
   two end faces for connectivity analysis.
2. Set **Pixel dimension (mm)** to the in-plane pixel size and **Distance
   between images (mm)** to the spacing between adjacent slices. Use the
   calibration of your scan and a decimal point, for example `0.1` and `0.5`.
3. Adjust the crop to the image dimensions. For the full frame, set both minima
   to zero, **X max** to the width and **Y max** to the height in pixels.
   Disable **Circular Mask** for a rectangular sample or check the circle
   position and margin in **Crop/Mask** for a cylinder.
4. Choose a threshold for the dark pores against the brighter solid material.
   Click **RUN ANALYSIS** and check that **Processed Images** equals the number
   of selected slices.
5. Open **Image Analysis** to inspect individual slices. Use **Export CSV
   (Pore Analysis)** for per-slice metrics, **Export CSV (3D Volumes)** for
   closed components or **Export STL** for a mesh.

## Verify the installation

For a source installation, run these commands in PowerShell from the project
root. The tests generate synthetic images in temporary folders, so no XCT
dataset is required.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Version 1.1.1 runs 29 tests and should finish with `OK`. To check one known
volume independently of the desktop interface, run just the following test.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_algorithms.py -k single_slice_closed_pore_volume -v
```

The [test](tests/test_algorithms.py) checks that a six-pixel closed pore in
one interior slice contributes `6 × (0.2 mm)² × 0.5 mm = 0.12 mm³` to the total
internal volume. Expect one test ending in `OK`.

### Troubleshooting

- **Python launcher cannot find 3.13** — run `py -0p` to list installations.
  If the launcher is unavailable, use `python -m venv .venv` after checking
  that `python --version` reports Python 3.13.
- **Missing module** — check that you are in the project root and repeat the
  dependency installation with `.\.venv\Scripts\python.exe`.
- **Tkinter error** — run `py -3.13 -m tkinter`. If the test window fails to
  open, check the desktop session and the Tcl/Tk component of your Python installation.

For further help, follow the [support instructions](CONTRIBUTING.md#ask-for-help).
