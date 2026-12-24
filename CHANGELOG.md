# Changelog

All notable changes to CPA – CECOVI Pore Analysis will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.1] - 2026-12-24

### Added

- Added software citation metadata, author ORCIDs and a summary for Zenodo.

### Fixed

- Restored the missing version heading for 1.1.0. The application code and
  analysis methods are unchanged from 1.1.0.

## [1.1.0] - 2026-12-24

### Added

- Interactive image analysis window.
- Image navigation based on the physical height of the sample.
- Original and binarized image visualization.
- Color-coded visualization of open and closed pores.
- Interactive filters for open and closed pores.
- Stacked histograms of pore area distribution.
- CSV export of individual pore measurements.
- CSV export of pore area distributions.
- Export of original and binarized images.
- Export of distribution charts in PNG and TIFF formats.
- Automated tests for image analysis functionalities.

### Changed

- Refactored the main application to separate graphical interface
  components from processing logic.
- Modularized configuration, image processing, preview,
  results management and export functions.
- Centralized chart generation in a dedicated module.
- Updated application documentation and help window.

### Fixed

- Corrected total and open porosity when a pore is the most frequent label in a slice.
- Included isolated closed pores in 3D component counts and internal volume totals.
- Added padding before STL export.

## [1.0.0]

### Added

- Initial release of CPA – CECOVI Pore Analysis.
- Image segmentation and preprocessing.
- Two-dimensional pore characterization.
- Three-dimensional pore reconstruction.
- Open and closed pore classification.
- Porosity calculation.
- STL mesh export.
- Graphical user interface.

[Unreleased]: https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/compare/v1.1.1...HEAD
[1.1.1]: https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/FernandoFog/CPA-CECOVI-Pore-Analysis/releases/tag/v1.0.0
