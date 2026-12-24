"""Preparación de imágenes y valores de histograma para la vista previa."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .image_processing import (
    build_circular_mask,
    crop_image,
    grayscale,
    read_rgb,
    threshold_preview,
)
from .models import MaskConfig, ThresholdConfig


@dataclass
class Preview:
    original: np.ndarray
    masked: np.ndarray
    binary: np.ndarray
    histogram_values: np.ndarray
    threshold: int


def prepare_preview(path: str, mask_cfg: MaskConfig, thr_cfg: ThresholdConfig) -> Preview | None:
    original = read_rgb(path)
    if original is None:
        return None
    crop = crop_image(original, mask_cfg, clip=True)
    if crop.size == 0:
        return None

    mask = build_circular_mask(crop.shape[:2], mask_cfg, purpose="preview")
    gray = grayscale(crop, thr_cfg.apply_smoothing, rgb=True)
    threshold = thr_cfg.manual_threshold
    if threshold is None:
        raise ValueError("La vista previa requiere un umbral manual.")
    binary = threshold_preview(gray, threshold)
    crop[~mask] = 0
    binary[~mask] = 0

    return Preview(original, crop, binary, gray[mask], threshold)
