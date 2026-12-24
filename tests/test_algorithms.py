"""Scientific checks using synthetic TIFF stacks with known voxel counts."""

import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image
import trimesh

if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend_poros.analysis_2d import compute_per_image_analysis
from backend_poros.export import export_pores_stl
from backend_poros.models import GeometryConfig, MaskConfig, StlExportConfig, ThresholdConfig
from backend_poros.pipeline import run_full_analysis
from backend_poros.pores3d import construir_volumen_3d


class AlgorithmTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.geometry = GeometryConfig(pixel_size_mm=0.2, slice_distance_mm=0.5)
        self.mask = MaskConfig((0, 10, 0, 10), use_circular_mask=False)
        self.stack = np.full((4, 10, 10), 255, dtype=np.uint8)

    def analyze(self, threshold=None):
        paths = []
        for z, pixels in enumerate(self.stack):
            path = self.folder / f"slice_{z:02}.tif"
            Image.fromarray(pixels).save(path)
            paths.append(str(path))
        return run_full_analysis(
            paths, self.mask, threshold or ThresholdConfig(manual_threshold=60), self.geometry
        )

    def mixed_sample(self):
        # Through channel (2 pixels per slice) and sealed 2 x 3 x 2 cavity.
        self.stack[:, 1, 1:3] = 0
        self.stack[1:3, 5:7, 4:7] = 0
        return self.analyze()

    def test_manual_threshold_is_strict_and_crop_excludes_dark_border(self):
        self.stack[1, 0] = 0
        self.stack[1, 2, 3:7] = [0, 59, 60, 61]
        self.mask = MaskConfig((1, 5, 2, 8), use_circular_mask=False)
        result = self.analyze()
        expected = np.zeros((4, 6), dtype=bool)
        expected[1, 1:3] = True
        np.testing.assert_array_equal(
            result.segmentation.labels_by_image["slice_01.tif"] > 0, expected
        )

    def test_binary_input_without_otsu(self):
        self.stack[0, 3:5, 3:6] = 0
        result = self.analyze(ThresholdConfig(use_otsu=False))
        self.assertEqual([p.area_px for p in result.segmentation.pore_areas], [6])

    def test_diagonal_pixels_connect_within_slices_but_not_across_slices(self):
        self.stack[0, 2, 2] = self.stack[0, 3, 3] = 0
        self.stack[1, 4, 4] = 0
        result = self.analyze()
        self.assertEqual([p.area_px for p in result.segmentation.pore_areas], [2, 1])
        self.assertEqual(len(result.external_pore_ids), 1)
        self.assertEqual(len(result.internal_pore_ids), 1)
        self.assertEqual(result.graph.graph.number_of_edges(), 0)

    def test_empty_stack_has_zero_porosity_and_no_internal_mesh(self):
        result = self.analyze()
        self.assertFalse(result.all_pore_ids)
        self.assertEqual(result.total_internal_volume_mm3, 0)
        rows = compute_per_image_analysis(result, self.mask, self.geometry)
        self.assertEqual([r.porosidad for r in rows], [0] * 4)
        with self.assertRaises(ValueError):
            export_pores_stl(result, self.geometry, str(self.folder / "empty.stl"), StlExportConfig())

    def test_open_channel_porosity_including_majority_pore_labels(self):
        for width in (4, 5, 6, 10):
            with self.subTest(width=width):
                self.stack.fill(255)
                self.stack[:, :, :width] = 0
                result = self.analyze()
                self.assertFalse(result.internal_pore_ids)
                rows = compute_per_image_analysis(result, self.mask, self.geometry)
                expected = width / 10
                self.assertEqual(
                    [(r.porosidad, r.porosidad_exterior) for r in rows],
                    [(expected, expected)] * 4,
                )

    def test_ten_slices_with_two_cavities_separated_by_solid(self):
        # Same footprint above and below a solid layer must not join the cavities.
        self.stack = np.full((10, 10, 10), 255, dtype=np.uint8)
        self.stack[:, 1, 1:3] = 0
        self.stack[1:4, 4:6, 4:7] = 0
        self.stack[5:9, 4:6, 4:7] = 0
        result = self.analyze()
        volumes = sorted(c.volume_mm3 for c in result.internal_components)
        np.testing.assert_allclose(volumes, [0.36, 0.48])
        self.assertAlmostEqual(result.total_internal_volume_mm3, 0.84)
        rows = compute_per_image_analysis(result, self.mask, self.geometry)
        self.assertEqual(len(rows), 10)
        self.assertAlmostEqual(sum(r.porosidad for r in rows) / 10, 62 / 1000)
        self.assertAlmostEqual(sum(r.porosidad_exterior for r in rows) / 10, 20 / 1000)

    def test_offset_circular_mask_and_lateral_boundary(self):
        # Radius 3, center (4, 6), 29 lattice points. Only x=9 touches the rim.
        self.mask = MaskConfig((0, 10, 0, 10), True, (-1, 1), 2)
        self.stack[1, 4, [2, 6, 9]] = 0
        result = self.analyze()
        labels = result.segmentation.labels_by_image["slice_01.tif"]
        self.assertEqual(labels[4, 2], 0)
        self.assertEqual(result.external_pore_ids, {labels[4, 9]})
        self.assertEqual(result.internal_pore_ids, {labels[4, 6]})
        row = compute_per_image_analysis(result, self.mask, self.geometry)[1]
        self.assertEqual(row.area_mascara_pixeles, 29)
        self.assertAlmostEqual(row.porosidad, 2 / 29)
        self.assertAlmostEqual(row.porosidad_exterior, 1 / 29)

    def test_open_connection_propagates_from_either_end_or_side(self):
        for face in ("first", "last", "side"):
            with self.subTest(face=face):
                self.stack.fill(255)
                self.stack[1:3, 5, 4] = 0
                if face == "side":
                    self.stack[1, 5, :4] = 0
                else:
                    self.stack[0 if face == "first" else -1, 5, 4] = 0
                result = self.analyze()
                self.assertEqual(len(result.external_pore_ids), 2 if face == "side" else 3)
                self.assertFalse(result.internal_pore_ids)

    def test_mixed_porosity_and_area_in_square_centimeters(self):
        rows = compute_per_image_analysis(self.mixed_sample(), self.mask, self.geometry)
        self.assertEqual([r.pixeles_poro for r in rows], [2, 8, 8, 2])
        for row, total in zip(rows, [0.02, 0.08, 0.08, 0.02]):
            self.assertAlmostEqual(row.porosidad, total)
            self.assertAlmostEqual(row.porosidad_exterior, 0.02)
            self.assertAlmostEqual(row.area_poros_cm2, row.pixeles_poro * 0.0004)

    def test_single_pixel_contour_and_wall_units(self):
        self.stack[1, 0, 0] = 0
        row = compute_per_image_analysis(self.analyze(), self.mask, self.geometry)[1]
        # Marching squares at half intensity gives a diamond with unit diagonals.
        perimeter = 2 * math.sqrt(2)
        self.assertAlmostEqual(row.longitud_contorno_px, perimeter)
        self.assertAlmostEqual(row.longitud_contorno_cm, perimeter * 0.02)
        self.assertAlmostEqual(row.area_pared_poros_cm2, perimeter * 0.02 * 0.05)
        self.assertAlmostEqual(row.area_pared_poros_exteriores_cm2, row.area_pared_poros_cm2)

    def test_closed_volume_and_independent_xy_z_scaling(self):
        for pixel, dz, expected in [(0.2, 0.5, 0.24), (0.4, 0.5, 0.96), (0.2, 1, 0.48)]:
            with self.subTest(pixel=pixel, dz=dz):
                self.geometry = GeometryConfig(pixel, dz)
                result = self.mixed_sample()
                self.assertEqual(len(result.all_pore_ids), 6)
                self.assertEqual(len(result.external_pore_ids), 4)
                self.assertEqual(len(result.internal_components), 1)
                component = result.internal_components[0]
                self.assertEqual(set(component.pore_ids), result.internal_pore_ids)
                self.assertAlmostEqual(component.volume_mm3, expected)
                self.assertAlmostEqual(result.total_internal_volume_mm3, expected)

    def test_branching_cavity_counts_each_pixel_once(self):
        self.stack[1, 4, 2:7] = 0
        self.stack[2, 4, [2, 6]] = 0
        result = self.analyze()
        self.assertEqual(result.graph.graph.number_of_edges(), 2)
        self.assertEqual(len(result.internal_components), 1)
        component = result.internal_components[0]
        self.assertEqual((component.n_pores_2d, component.n_slices), (3, 2))
        self.assertAlmostEqual(component.volume_mm3, 0.14)

    def test_separate_cavities_keep_individual_volumes(self):
        self.stack[1:3, 2, 2] = 0
        self.stack[1:3, 6, 5:8] = 0
        result = self.analyze()
        volumes = sorted(c.volume_mm3 for c in result.internal_components)
        np.testing.assert_allclose(volumes, [0.04, 0.12])
        self.assertAlmostEqual(result.total_internal_volume_mm3, 0.16)

    def test_single_slice_closed_pore_volume(self):
        self.stack[1, 3:5, 4:7] = 0
        result = self.analyze()
        self.assertEqual(len(result.internal_pore_ids), 1)
        self.assertAlmostEqual(result.total_internal_volume_mm3, 0.12)

    def test_reconstructed_voxels_by_connectivity(self):
        result = self.mixed_sample()
        expected = np.zeros_like(self.stack, dtype=bool)
        expected[1:3, 5:7, 4:7] = True
        for ids, target in [(result.internal_pore_ids, expected),
                            (result.external_pore_ids, (self.stack == 0) & ~expected),
                            (result.all_pore_ids, self.stack == 0)]:
            volume, _ = construir_volumen_3d(result.segmentation.labels_by_image, ids)
            np.testing.assert_array_equal(volume, target)

    def test_stl_is_watertight_and_preserves_physical_extents(self):
        result = self.mixed_sample()
        for group, size in [("Internal", [1, 0.4, 0.6]), ("External", [2, 0.2, 0.4])]:
            with self.subTest(group=group):
                path = self.folder / f"{group}.stl"
                export_pores_stl(result, self.geometry, str(path), StlExportConfig(tipo=group))
                mesh = trimesh.load_mesh(str(path))
                self.assertTrue(mesh.is_watertight)
                np.testing.assert_allclose(mesh.extents, size, atol=1e-6)


if __name__ == "__main__":
    unittest.main()
