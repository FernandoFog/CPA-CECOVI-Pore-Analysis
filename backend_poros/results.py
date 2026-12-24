"""Resumen y consulta por altura de los resultados de un análisis."""

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .models import AnalysisResult, GeometryConfig, SegmentationResult


def format_results_summary(analysis: AnalysisResult) -> str:
    """Mantiene separados los recuentos de poros 2D y componentes 3D."""
    return (
        "=== ANALYSIS COMPLETED ===\n\n"
        f"Processed Images: {len(analysis.segmentation.labels_by_image)}\n"
        f"Internal Pores (Closed): {len(analysis.internal_pore_ids)}\n"
        f"Total Internal Pore Volume: {analysis.total_internal_volume_mm3:.4f} mm³\n\n"
        f"3D components detected: {len(analysis.internal_components)}\n"
        f"Pores connected to the outside: {len(analysis.external_pore_ids)}\n"
    )


@dataclass
class SliceDistribution:
    """Datos del histograma y de los filtros usados para mostrar y exportar un corte."""

    index: int
    diameter: bool
    edges: np.ndarray
    counts: dict[str, np.ndarray]
    values: np.ndarray
    n_open: int
    n_closed: int


class SliceSeries:
    """Índice de las áreas 2D por corte, en el orden de carga del análisis."""

    def __init__(
        self,
        paths: list[str],
        segmentation: SegmentationResult,
        geometry: GeometryConfig,
        *,
        external_pore_ids: set[int],
    ):
        self.paths = tuple(paths)
        self.step_mm = geometry.slice_distance_mm
        self.pixel_mm = geometry.pixel_size_mm
        self.height_mm = len(paths) * self.step_mm
        if not all(math.isfinite(v) and v > 0 for v in (self.height_mm, self.step_mm, self.pixel_mm)):
            raise ValueError("Enter positive scale values and run the analysis again.")

        names = [Path(path).name for path in paths]
        if len(set(names)) != len(names):
            raise ValueError("Each slice must have a unique file name. Rename duplicates and run the analysis again.")
        if set(names) != segmentation.labels_by_image.keys():
            raise ValueError("Some slices were not analyzed. Check the image files and run the analysis again.")

        # Indexar una sola vez para que mover el control no recorra toda la muestra.
        self._labels = [segmentation.labels_by_image[name] for name in names]
        areas = {name: [] for name in names}
        connected = {name: [] for name in names}
        pore_ids = {name: [] for name in names}
        for record in segmentation.pore_areas:
            areas[record.image_name].append(record.area_px)
            connected[record.image_name].append(record.pore_id in external_pore_ids)
            pore_ids[record.image_name].append(record.pore_id)
        self._areas_px = [np.asarray(areas[name], dtype=float) for name in names]
        self._open = [np.asarray(connected[name], dtype=bool) for name in names]
        self._pore_ids = [np.asarray(pore_ids[name], dtype=np.int32) for name in names]
        max_px = max((values.max() for values in self._areas_px if values.size), default=1)
        self._limits_px = np.array([1, max_px], dtype=float)

    def index_at_height(self, height_mm: float) -> int:
        """Cada corte cubre [i·Δz, (i+1)·Δz). El último incluye la cara superior."""
        if not math.isfinite(height_mm) or height_mm < 0 or (
            height_mm > self.height_mm and not math.isclose(height_mm, self.height_mm)
        ):
            raise ValueError("Height is outside the sample.")
        position = height_mm / self.step_mm
        # Evitar que 0.3 / 0.1 se ubique en el corte anterior por redondeo binario.
        if math.isclose(position, round(position), rel_tol=1e-12):
            position = round(position)
        return min(int(position), len(self.paths) - 1)

    def bounds_mm(self, index: int) -> tuple[float, float]:
        return index * self.step_mm, (index + 1) * self.step_mm

    def binary_image(self, index: int) -> np.ndarray:
        """Región analizada con todos los poros en blanco, sin volver a umbralizar."""
        return (self._labels[index] > 0).astype(np.uint8) * 255

    def connectivity_image(
        self,
        index: int,
        *,
        open_color: tuple[int, int, int] | None,
        closed_color: tuple[int, int, int] | None,
    ) -> np.ndarray:
        """Colorea la segmentación del corte. Un color ausente oculta esa categoría."""
        labels = self._labels[index]
        image = np.zeros((*labels.shape, 3), dtype=np.uint8)
        if open_color is None and closed_color is None:
            return image
        opened = np.isin(labels, self._pore_ids[index][self._open[index]])
        if open_color is not None:
            image[opened] = open_color
        if closed_color is not None:
            image[(labels > 0) & ~opened] = closed_color
        return image

    def _sizes(self, areas_px: np.ndarray, diameter: bool) -> np.ndarray:
        areas_mm2 = areas_px * self.pixel_mm ** 2
        if diameter:
            return 2 * np.sqrt(areas_mm2 / np.pi)
        return areas_mm2

    def pore_sizes(self, index: int, *, diameter: bool) -> np.ndarray:
        """Un valor por poro 2D, incluidos los conectados al exterior."""
        return self._sizes(self._areas_px[index], diameter)

    def pore_sizes_by_connectivity(self, index: int, *, diameter: bool) -> tuple[np.ndarray, np.ndarray]:
        """Separa poros abiertos y cerrados según su conexión 3D con el exterior."""
        sizes = self.pore_sizes(index, diameter=diameter)
        connected = self._open[index]
        return sizes[connected], sizes[~connected]

    def distribution(
        self, index: int, *, diameter: bool, include_open: bool, include_closed: bool
    ) -> SliceDistribution:
        opened, closed = self.pore_sizes_by_connectivity(index, diameter=diameter)
        groups = {}
        if include_open:
            groups["Open"] = opened
        if include_closed:
            groups["Closed"] = closed
        edges = self.bin_edges(diameter=diameter)
        counts = {name: np.histogram(values, bins=edges)[0] for name, values in groups.items()}
        visible = np.concatenate(list(groups.values())) if groups else np.empty(0)
        return SliceDistribution(index, diameter, edges, counts, visible, opened.size, closed.size)

    def selected_pores(self, distribution: SliceDistribution):
        """Conserva el ID global y el orden original, incluso al filtrar por conectividad."""
        i = distribution.index
        areas = self.pore_sizes(i, diameter=False)
        diameters = self.pore_sizes(i, diameter=True)
        for j, pore_id in enumerate(self._pore_ids[i]):
            group = "Open" if self._open[i][j] else "Closed"
            if group in distribution.counts:
                yield int(pore_id), group, int(self._areas_px[i][j]), areas[j], diameters[j]

    def bin_edges(self, *, diameter: bool) -> np.ndarray:
        """Intervalos logarítmicos comunes a todos los cortes de la muestra."""
        low, high = self._sizes(self._limits_px, diameter)
        start = math.floor(math.log10(low) * 2) / 2
        stop = max(start + 1, math.ceil(math.log10(high) * 2) / 2)
        edges = np.logspace(start, stop, int(8 * (stop - start)) + 1)
        edges[0] = min(edges[0], low)
        edges[-1] = max(edges[-1], high)
        return edges
