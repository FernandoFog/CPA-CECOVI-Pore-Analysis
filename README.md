# CPA-CECOVI-Pore-Analysis

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25607573.svg)](https://doi.org/10.5281/zenodo.25607573)

An open-source Python workflow for pore characterization in pervious concrete using X-ray computed tomography (XCT).

## Citation

Please cite the version you used. For v1.1.1, use the following reference.

Fogliatti, F., & Carrasco, M. F. (2026). *CPA – CECOVI Pore Analysis* (v1.1.1) [Software]. Zenodo. [https://doi.org/10.5281/zenodo.25607574](https://doi.org/10.5281/zenodo.25607574)

## 🔬 Overview

CPA-CECOVI-Pore-Analysis is a modular software tool designed to analyze pore structures from XCT image stacks. It provides a reproducible and transparent workflow for segmenting pores, reconstructing 3D connectivity, and extracting quantitative metrics.

The software is particularly suited for pervious concrete analysis but can be extended to other porous materials.



## ⚙️ Features

- Image preprocessing (ROI cropping and circular masking)
- Thresholding (manual or Otsu)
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

## 📦 Installation

```bash
git clone https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis
cd CPA-CECOVI-Pore-Analysis
pip install -r requirements.txt
