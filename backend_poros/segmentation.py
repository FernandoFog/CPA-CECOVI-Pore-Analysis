from __future__ import annotations

import os
from typing import Dict, List, Tuple

import numpy as np
from skimage import measure

from .image_processing import (
    build_circular_mask,
    crop_image,
    grayscale,
    imread_unicode,
    segment_pores,
)
from .models import MaskConfig, ThresholdConfig, PoreAreaRecord, SegmentationResult


def _segment_gray(
    gray: np.ndarray,
    thr_cfg: ThresholdConfig,
) -> Tuple[np.ndarray, np.ndarray, int]:
    """
    A partir de una imagen en escala de grises, calcula:
      - poros: máscara booleana (True = poro)
      - labels: matriz de etiquetas (int32, 0=fondo, 1..N = poro)
      - num_poros: cantidad de poros detectados
    """
    poros = segment_pores(gray, thr_cfg)
    labels, num_poros = measure.label(poros, connectivity=2, return_num=True)
    labels = labels.astype(np.int32)
    return poros, labels, num_poros


def procesar_imagenes(
    image_paths: List[str],
    mask_cfg: MaskConfig,
    thr_cfg: ThresholdConfig,
) -> SegmentationResult:
    """
    Procesa una lista de paths a imágenes de tomografía.
    Devuelve:
      - labels_by_image: dict[nombre_imagen] -> matriz de etiquetas (int32, 0=fondo).
        Las etiquetas son GLOBALMENTE únicas entre cortes (offset acumulado).
      - pore_areas: lista de PoreAreaRecord (imagen, id_poro_global, área_en_pixeles).
    """
    labels_by_image: Dict[str, np.ndarray] = {}
    pore_areas: List[PoreAreaRecord] = []

    offset_poros = 0  # para que los IDs de poro no se repitan entre imágenes

    for path in image_paths:
        nombre = os.path.basename(path)

        imagen_color = imread_unicode(path)
        if imagen_color is None:
            print(f"[procesar_imagenes] ⚠ No se pudo leer: {path}")
            continue

        imagen_crop = crop_image(imagen_color, mask_cfg)
        mask_circ = build_circular_mask(imagen_crop.shape[:2], mask_cfg)
        gris = grayscale(imagen_crop, getattr(thr_cfg, "apply_smoothing", False))

        # Forzamos fuera del círculo a valor alto (fondo "blanco")
        gris_masked = gris.copy()
        gris_masked[~mask_circ] = 255

        # Segmentación
        poros, etiquetas_locales, num_poros = _segment_gray(gris_masked, thr_cfg)

        # Forzamos fuera del círculo a fondo
        poros[~mask_circ] = False
        etiquetas_locales[~mask_circ] = 0

        # Aplicar offset global: etiquetas >0 se desplazan
        etiquetas_globales = etiquetas_locales.copy()
        etiquetas_globales[etiquetas_globales > 0] += offset_poros

        # Actualizar offset
        offset_poros += num_poros

        labels_by_image[nombre] = etiquetas_globales

        # Cálculo de áreas
        props = measure.regionprops(etiquetas_globales)
        for region in props:
            pore_id = int(region.label)
            area = int(region.area)
            pore_areas.append(PoreAreaRecord(image_name=nombre, pore_id=pore_id, area_px=area))

    return SegmentationResult(labels_by_image=labels_by_image, pore_areas=pore_areas)
