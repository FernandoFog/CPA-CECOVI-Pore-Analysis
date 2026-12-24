from __future__ import annotations

from typing import List

# Mantener disponible la ruta de importación anterior.
from .export import export_pores_stl as export_pores_stl
from .models import MaskConfig, ThresholdConfig, GeometryConfig, AnalysisResult
from .segmentation import procesar_imagenes
from .overlaps import calcular_superposiciones
from .graph_3d import construir_grafo_ids
from .pores3d import (
    obtener_todos_los_ids,
    obtener_ids_exteriores,
    compute_internal_components,
    compute_internal_components_volumes,
)


def run_full_analysis(
    image_paths: List[str],
    mask_cfg: MaskConfig,
    thr_cfg: ThresholdConfig,
    geom_cfg: GeometryConfig,
) -> AnalysisResult:
    """
    Ejecuta TODO el pipeline:
      1) Segmenta poros en cada corte
      2) Calcula superposiciones entre cortes consecutivos
      3) Construye el grafo 3D por ID
      4) Detecta poros conectados al exterior (base, techo, borde)
      5) Determina poros internos (cerrados)
      6) Agrupa poros internos en componentes 3D y calcula volúmenes mm³

    Devuelve AnalysisResult con toda la información necesaria para la GUI.
    """
    # 1) Segmentación 2D
    seg_result = procesar_imagenes(image_paths, mask_cfg, thr_cfg)

    # 2) Superposiciones entre cortes
    overlaps = calcular_superposiciones(seg_result.labels_by_image)

    # 3) Incluir también los poros que no se solapan con cortes vecinos.
    ids_todos = obtener_todos_los_ids(seg_result.labels_by_image)
    graph_result = construir_grafo_ids(overlaps, pore_ids=ids_todos)

    # 4) Poros exteriores / interiores
    _, ids_conectados_exterior = obtener_ids_exteriores(
        seg_result.labels_by_image,
        mask_cfg,
        graph_result.graph,
    )

    external_ids = ids_conectados_exterior
    internal_ids = ids_todos - external_ids

    # 5) Componentes internas (poros 3D cerrados)
    internal_components_sets = compute_internal_components(
        graph_result.graph,
        internal_ids,
    )

    # 6) Calcular volúmenes de poros internos

    internal_components = compute_internal_components_volumes(
        internal_components_sets,
        seg_result.pore_areas,
        geom_cfg,
    )

    total_internal_volume_mm3 = sum(c.volume_mm3 for c in internal_components)

    return AnalysisResult(
        segmentation=seg_result,
        overlaps=overlaps,
        graph=graph_result,
        all_pore_ids=ids_todos,
        external_pore_ids=external_ids,
        internal_pore_ids=internal_ids,
        internal_components=internal_components,
        total_internal_volume_mm3=total_internal_volume_mm3,
    )
