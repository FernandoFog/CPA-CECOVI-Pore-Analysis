"""Operaciones sobre los píxeles de un corte, compartidas por la vista previa y el análisis."""

from __future__ import annotations

from typing import Literal

import cv2
import numpy as np
from skimage.filters import threshold_otsu

from .models import MaskConfig, ThresholdConfig


def imread_unicode(path: str) -> np.ndarray | None:
    with open(path, "rb") as f:
        data = np.frombuffer(f.read(), np.uint8)
    return cv2.imdecode(data, cv2.IMREAD_COLOR)


def read_rgb(path: str) -> np.ndarray | None:
    image = imread_unicode(path)
    if image is None:
        return None
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def image_resolution(path: str) -> tuple[int, int] | None:
    image = imread_unicode(path)
    if image is None:
        return None
    height, width = image.shape[:2]
    return width, height


def crop_image(image: np.ndarray, mask_cfg: MaskConfig, *, clip: bool = False) -> np.ndarray:
    y_min, y_max, x_min, x_max = mask_cfg.crop
    # Solo la vista previa limita los índices negativos a cero.
    if clip:
        h, w = image.shape[:2]
        y_min, y_max = max(0, min(h, y_min)), max(0, min(h, y_max))
        x_min, x_max = max(0, min(w, x_min)), max(0, min(w, x_max))
    return image[y_min:y_max, x_min:x_max].copy()


def circle_geometry(shape: tuple[int, int], mask_cfg: MaskConfig) -> tuple[np.ndarray, int]:
    """Devuelve la distancia al centro al cuadrado para cada píxel y el radio."""
    h, w = shape
    dy, dx = mask_cfg.circle_center_offset
    cy, cx = h // 2 + dy, w // 2 + dx
    radius = min(h, w) // 2 - mask_cfg.circle_margin
    y, x = np.ogrid[:h, :w]
    return (x - cx) ** 2 + (y - cy) ** 2, radius


def build_circular_mask(
    shape: tuple[int, int],
    mask_cfg: MaskConfig,
    *,
    purpose: Literal["segmentation", "preview", "analysis_2d"] = "segmentation",
) -> np.ndarray:
    if not mask_cfg.use_circular_mask:
        return np.ones(shape, dtype=bool)

    dist2, radius = circle_geometry(shape, mask_cfg)
    # Conservar el tratamiento histórico de radios no positivos en cada etapa.
    if purpose == "preview":
        radius = max(1, radius)
    elif purpose == "analysis_2d" and radius <= 0:
        return np.zeros(shape, dtype=bool)
    return dist2 <= radius ** 2


def grayscale(image: np.ndarray, smooth: bool, *, rgb: bool = False) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY if rgb else cv2.COLOR_BGR2GRAY)
    if smooth:
        gray = cv2.medianBlur(gray, 3)
        gray = cv2.GaussianBlur(gray, (3, 3), 0)
    return gray


def segment_pores(gray: np.ndarray, thr_cfg: ThresholdConfig) -> np.ndarray:
    """Máscara booleana para el análisis. El umbral es estricto."""
    gray = gray.astype(np.uint8)
    threshold = thr_cfg.manual_threshold
    if threshold is None:
        if not thr_cfg.use_otsu and len(np.unique(gray)) <= 2:
            return gray == 0
        threshold = threshold_otsu(gray)
    return gray < threshold


def threshold_preview(gray: np.ndarray, threshold: int) -> np.ndarray:
    """En pantalla también se muestran en blanco los píxeles iguales al umbral."""
    _, binary = cv2.threshold(gray, threshold, 255, cv2.THRESH_BINARY_INV)
    return binary
