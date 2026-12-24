"""Parámetros iniciales y conversión de los valores del formulario sin depender de Tk."""

from .models import GeometryConfig, MaskConfig, StlExportConfig, ThresholdConfig


DEFAULT_MASK = MaskConfig(crop=(10, 745, 15, 750))
DEFAULT_GEOMETRY = GeometryConfig(pixel_size_mm=0.1, slice_distance_mm=0.5)
DEFAULT_THRESHOLD = 60
DEFAULT_STL = StlExportConfig()


def _as_int(value: str, fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return fallback


def _as_float(value: str, fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError, OverflowError):
        return fallback


def build_mask_config(
    *,
    y_min: str,
    y_max: str,
    x_min: str,
    x_max: str,
    use_circle: bool,
    dy: str,
    dx: str,
    margin: str,
) -> MaskConfig:
    # Los valores de respaldo de campos inválidos difieren de los iniciales.
    return MaskConfig(
        crop=(
            _as_int(y_min, 0), _as_int(y_max, 100),
            _as_int(x_min, 0), _as_int(x_max, 100),
        ),
        use_circular_mask=bool(use_circle),
        circle_center_offset=(_as_int(dy, 0), _as_int(dx, 0)),
        circle_margin=_as_int(margin, 0),
    )


def build_threshold_config(threshold: float, smooth: bool) -> ThresholdConfig:
    return ThresholdConfig(
        use_otsu=False, manual_threshold=int(threshold), apply_smoothing=bool(smooth)
    )


def build_geometry_config(pixel_size: str, slice_distance: str) -> GeometryConfig:
    return GeometryConfig(
        pixel_size_mm=_as_float(pixel_size, DEFAULT_GEOMETRY.pixel_size_mm),
        slice_distance_mm=_as_float(slice_distance, DEFAULT_GEOMETRY.slice_distance_mm),
    )


def build_stl_export_config(
    *,
    tipo: str,
    aplicar_gaussiano: bool,
    aplicar_taubin: bool,
    sigma_z: str,
    sigma_xy: str,
    iteraciones_taubin: str,
) -> StlExportConfig:
    return StlExportConfig(
        tipo=tipo,
        aplicar_gaussiano=bool(aplicar_gaussiano),
        aplicar_taubin=bool(aplicar_taubin),
        sigma_z=_as_float(sigma_z, DEFAULT_STL.sigma_z),
        sigma_xy=_as_float(sigma_xy, DEFAULT_STL.sigma_xy),
        iteraciones_taubin=_as_int(iteraciones_taubin, DEFAULT_STL.iteraciones_taubin),
    )
