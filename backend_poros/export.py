"""Exportaciones de imágenes, datos de poros y geometría STL."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import List

from PIL import Image

from .models import AnalysisResult, GeometryConfig, ImageAnalysisRecord, StlExportConfig
from .results import SliceDistribution, SliceSeries
from .pores3d import (
    construir_volumen_3d,
    recortar_volumen_a_bbox,
    volumen_a_stl,
    suavizar_volumen_gaussiano,
    agregar_padding_volumen,
    extraer_malla_desde_volumen,
    suavizar_malla_taubin,
)


def _image_target(series: SliceSeries, output_path: str | Path) -> Path:
    target = Path(output_path)
    if target.suffix.lower() not in {".png", ".tif", ".tiff"}:
        raise ValueError("Choose a PNG or TIFF file.")
    if target.exists():
        source_paths = (Path(path).resolve() for path in series.paths)
        if target.resolve() in source_paths:
            raise ValueError("Choose a different name to keep the source images intact.")
    return target


def export_slice_image(series: SliceSeries, image: Image.Image, output_path: str | Path) -> str:
    """Guarda los píxeles de la vista activa antes del ajuste al tamaño de pantalla."""
    target = _image_target(series, output_path)
    image.save(target)
    return str(target)


def export_slice_chart(
    series: SliceSeries, distribution: SliceDistribution, output_path: str | Path, *, height_mm: float
) -> str:
    """Guarda el histograma filtrado a 300 ppp sin alterar la figura interactiva."""
    from .charts import distribution_figure

    target = _image_target(series, output_path)
    figure = distribution_figure(series, distribution, height_mm=height_mm)
    try:
        figure.savefig(target, dpi=300, facecolor="white", transparent=False)
    finally:
        figure.clear()
    return str(target)


def export_slice_csv(
    series: SliceSeries,
    distribution: SliceDistribution,
    output_path: str | Path,
    *,
    height_mm: float,
    histogram: bool,
) -> str:
    """Exporta los poros visibles o los intervalos exactos del histograma mostrado."""
    if Path(output_path).suffix.lower() != ".csv":
        raise ValueError("Choose a CSV file.")
    if not distribution.counts:
        raise ValueError("Select Open or Closed before exporting.")
    index = distribution.index
    if series.index_at_height(height_mm) != index:
        raise ValueError("The selected height does not match the slice.")
    start, end = series.bounds_mm(index)
    header = [
        "image", "slice_number", "height_mm", "slice_start_mm", "slice_end_mm",
        "sample_height_mm", "slice_distance_mm", "pixel_size_mm", "filters",
    ]
    metadata = [
        Path(series.paths[index]).name, index + 1, f"{height_mm:.12g}", f"{start:.12g}",
        f"{end:.12g}", f"{series.height_mm:.12g}", series.step_mm, series.pixel_mm,
        "+".join(distribution.counts),
    ]
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        if histogram:
            writer.writerow(header + [
                "metric", "unit", "bin_lower", "bin_upper", "open_count", "closed_count",
                "total_count", "slice_pore_count", "slice_mean", "slice_max",
            ])
            metric = ["equivalent_diameter", "mm"] if distribution.diameter else ["area", "mm2"]
            values = distribution.values
            summary = [
                values.size,
                f"{values.mean():.15g}" if values.size else "",
                f"{values.max():.15g}" if values.size else "",
            ]
            counts = distribution.counts
            edges = distribution.edges
            for i, (lower, upper) in enumerate(zip(edges, edges[1:])):
                # Una celda vacía indica un grupo oculto. El cero indica un grupo visible sin poros.
                opened = counts["Open"][i] if "Open" in counts else ""
                closed = counts["Closed"][i] if "Closed" in counts else ""
                total = sum(group[i] for group in counts.values())
                writer.writerow(metadata + metric + [lower, upper, opened, closed, total] + summary)
        else:
            writer.writerow(header + [
                "pore_id", "connectivity", "area_px", "area_mm2", "equivalent_diameter_mm",
            ])
            for pore_id, group, pixels, area, diameter in series.selected_pores(distribution):
                writer.writerow([*metadata, pore_id, group, pixels, f"{area:.15g}", f"{diameter:.15g}"])
    return str(output_path)


def export_volumes_csv(analysis: AnalysisResult, output_path: str | Path) -> str:
    """Exporta los componentes internos ordenados por volumen decreciente."""
    components = sorted(analysis.internal_components, key=lambda c: c.volume_mm3, reverse=True)
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["id", "vol_mm3", "n_slices"])
        for c in components:
            writer.writerow([c.component_id, f"{c.volume_mm3:.5f}", c.n_slices])
    return str(output_path)


def export_per_image_analysis_to_csv(
    records: List[ImageAnalysisRecord],
    output_path: str | Path,
) -> str:
    """
    Exporta los registros a un CSV.
    """
    output_path = str(output_path)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow([
            "imagen",
            "pixeles_poro",
            "area_mascara_pixeles",
            "porosidad",
            "area_poros_cm2",
            "longitud_contorno_px",
            "longitud_contorno_cm",
            "area_pared_poros_cm2",
            "porosidad_exterior",
            "area_pared_poros_exteriores_cm2",
        ])

        for r in records:
            writer.writerow([
                r.image_name,
                r.pixeles_poro,
                r.area_mascara_pixeles,
                f"{r.porosidad:.6f}",
                f"{r.area_poros_cm2:.6f}",
                f"{r.longitud_contorno_px:.2f}",
                f"{r.longitud_contorno_cm:.4f}",
                f"{r.area_pared_poros_cm2:.6f}",
                f"{r.porosidad_exterior:.6f}",
                f"{r.area_pared_poros_exteriores_cm2:.6f}",
            ])

    return output_path


def export_pores_stl(
    analysis: AnalysisResult,
    geom_cfg: GeometryConfig,
    ruta_stl: str,
    export_cfg: StlExportConfig,
) -> tuple[int, str]:

    tipo = export_cfg.tipo
    aplicar_gaussiano = export_cfg.aplicar_gaussiano
    aplicar_taubin = export_cfg.aplicar_taubin
    sigma_z = export_cfg.sigma_z
    sigma_xy = export_cfg.sigma_xy
    iteraciones_taubin = export_cfg.iteraciones_taubin

    if tipo == "Internal":
        pore_ids = analysis.internal_pore_ids
    elif tipo == "External":
        pore_ids = analysis.external_pore_ids
    elif tipo == "All":
        pore_ids = analysis.all_pore_ids
    else:
        raise ValueError("tipo debe ser 'Internal', 'External' o 'All'")

    if not pore_ids:
        raise ValueError(f"No hay poros {tipo} para exportar.")

    volumen, _ = construir_volumen_3d(
        analysis.segmentation.labels_by_image,
        pore_ids,
    )

    volumen_recortado = recortar_volumen_a_bbox(volumen)
    if volumen_recortado is None:
        raise ValueError("El volumen está vacío después del recorte.")

    volumen_para_exportar = volumen_recortado

    if aplicar_gaussiano:
        volumen_para_exportar = suavizar_volumen_gaussiano(
            volumen_para_exportar,
            sigma_z=sigma_z,
            sigma_xy=sigma_xy,
        )

    volumen_para_exportar = agregar_padding_volumen(
        volumen_para_exportar,
        pad_width=1,
        valor=0.0,
    )

    if aplicar_taubin:
        verts, faces = extraer_malla_desde_volumen(
            volumen_para_exportar,
            geom_cfg,
            level=0.5,
        )
        mesh = suavizar_malla_taubin(
            verts,
            faces,
            iteraciones=iteraciones_taubin,
        )
        mesh.export(ruta_stl)
    else:
        volumen_a_stl(
            volumen_para_exportar,
            geom_cfg,
            ruta_stl,
        )

    return len(pore_ids), ruta_stl
