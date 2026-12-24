import csv
import math
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from PIL import Image

if __name__ == "__main__" and not __package__:
    # Direct execution puts tests/ on the import path instead of the project root.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend_poros.charts import distribution_figure
from backend_poros.export import export_slice_chart, export_slice_csv, export_slice_image
from backend_poros.models import GeometryConfig, PoreAreaRecord, SegmentationResult
from backend_poros.results import SliceSeries


class SliceSeriesTests(unittest.TestCase):
    def setUp(self):
        self.paths = ["a.tif", "b.tif", "c.tif", "d.tif"]
        self.segmentation = SegmentationResult(
            labels_by_image={name: np.zeros((10, 10), dtype=int) for name in self.paths},
            pore_areas=[
                PoreAreaRecord("a.tif", 1, 1),
                PoreAreaRecord("a.tif", 2, 4),
                PoreAreaRecord("d.tif", 3, 100),
            ],
        )
        self.geometry = GeometryConfig(pixel_size_mm=0.2, slice_distance_mm=0.1)
        self.segmentation.labels_by_image["a.tif"][0, 0] = 1
        self.segmentation.labels_by_image["a.tif"][2:4, 2:4] = 2
        self.segmentation.labels_by_image["d.tif"][:] = 3
        self.series = SliceSeries(self.paths, self.segmentation, self.geometry, external_pore_ids={2, 3})

    def test_binary_image_uses_all_labels_without_modifying_them(self):
        binary = self.series.binary_image(0)
        self.assertEqual(binary.dtype, np.uint8)
        self.assertEqual(set(np.unique(binary)), {0, 255})
        self.assertEqual(np.count_nonzero(binary), 5)
        self.assertEqual(binary[0, 0], 255)
        self.assertEqual(binary[2, 2], 255)
        self.assertEqual(self.segmentation.labels_by_image["a.tif"][2, 2], 2)
        self.assertFalse(self.series.binary_image(1).any())

    def test_connectivity_image_matches_both_filters_and_leaves_labels_intact(self):
        blue = (100, 185, 239)
        orange = (255, 179, 90)
        labels = self.segmentation.labels_by_image["a.tif"]
        original = labels.copy()
        for opened in (blue, None):
            for closed in (orange, None):
                with self.subTest(opened=opened, closed=closed):
                    image = self.series.connectivity_image(0, open_color=opened, closed_color=closed)
                    expected = np.zeros((10, 10, 3), dtype=np.uint8)
                    if opened:
                        expected[2:4, 2:4] = blue
                    if closed:
                        expected[0, 0] = orange
                    np.testing.assert_array_equal(image, expected)
                    np.testing.assert_array_equal(labels, original)

        empty = self.series.connectivity_image(1, open_color=blue, closed_color=orange)
        self.assertFalse(empty.any())
        last = self.series.connectivity_image(3, open_color=blue, closed_color=orange)
        self.assertTrue(np.all(last == blue))

    def test_connectivity_uses_global_ids_and_preserves_bin_totals(self):
        opened, closed = self.series.pore_sizes_by_connectivity(0, diameter=False)
        np.testing.assert_allclose(opened, [0.16])
        np.testing.assert_allclose(closed, [0.04])
        for diameter in (True, False):
            edges = self.series.bin_edges(diameter=diameter)
            for index in range(len(self.paths)):
                opened, closed = self.series.pore_sizes_by_connectivity(index, diameter=diameter)
                all_sizes = self.series.pore_sizes(index, diameter=diameter)
                np.testing.assert_array_equal(
                    np.histogram(opened, edges)[0] + np.histogram(closed, edges)[0],
                    np.histogram(all_sizes, edges)[0],
                )

    def test_containing_slice_including_top_and_decimal_boundaries(self):
        self.assertAlmostEqual(self.series.height_mm, 0.4)
        for height, expected in [(0, 0), (0.099, 0), (0.1, 1), (0.29, 2), (0.3, 3), (0.4, 3)]:
            with self.subTest(height=height):
                self.assertEqual(self.series.index_at_height(height), expected)
        for height in (-0.01, 0.401, math.inf, math.nan):
            with self.assertRaises(ValueError):
                self.series.index_at_height(height)

    def test_areas_and_equivalent_diameters(self):
        areas = np.array([0.04, 0.16])
        np.testing.assert_allclose(self.series.pore_sizes(0, diameter=False), areas)
        np.testing.assert_allclose(self.series.pore_sizes(0, diameter=True), np.sqrt(4 * areas / np.pi))
        np.testing.assert_allclose(self.series.pore_sizes(3, diameter=False), [4.0])

    def test_bins_include_every_pore_and_preserve_empty_slices(self):
        for diameter in (True, False):
            edges = self.series.bin_edges(diameter=diameter)
            for index, expected_count in enumerate((2, 0, 0, 1)):
                values = self.series.pore_sizes(index, diameter=diameter)
                counts, _ = np.histogram(values, bins=edges)
                self.assertEqual(counts.sum(), expected_count)

    def test_single_empty_slice(self):
        empty = SegmentationResult({"a.tif": np.zeros((2, 2), dtype=int)}, [])
        series = SliceSeries(["a.tif"], empty, self.geometry, external_pore_ids=set())
        self.assertEqual(series.bounds_mm(0), (0, 0.1))
        self.assertEqual(series.index_at_height(series.height_mm), 0)
        self.assertEqual(series.pore_sizes(0, diameter=True).size, 0)

    def test_individual_csv_preserves_ids_scale_and_filters(self):
        selected = self.series.distribution(0, diameter=True, include_open=True, include_closed=False)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "corte_ñ.csv"
            export_slice_csv(self.series, selected, path, height_mm=0.075, histogram=False)
            with path.open(encoding="utf-8", newline="") as f:
                row, = csv.DictReader(f, delimiter=";")
            self.assertEqual(row["image"], "a.tif")
            self.assertEqual(row["height_mm"], "0.075")
            self.assertEqual(row["slice_number"], "1")
            self.assertEqual(row["pore_id"], "2")
            self.assertEqual(row["connectivity"], "Open")
            self.assertEqual(row["area_px"], "4")
            self.assertAlmostEqual(float(row["area_mm2"]), 0.16)
            self.assertAlmostEqual(float(row["equivalent_diameter_mm"]), math.sqrt(0.64 / math.pi))

    def test_histogram_csv_includes_empty_bins_and_skips_hidden_group(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "histogram.csv"
            for diameter in (True, False):
                for index in (0, 1):
                    selected = self.series.distribution(
                        index, diameter=diameter, include_open=False, include_closed=True
                    )
                    export_slice_csv(self.series, selected, path, height_mm=index * 0.1, histogram=True)
                    with path.open(encoding="utf-8", newline="") as f:
                        rows = list(csv.DictReader(f, delimiter=";"))
                    self.assertEqual(len(rows), len(selected.edges) - 1)
                    for i, row in enumerate(rows):
                        self.assertEqual(row["unit"], "mm" if diameter else "mm2")
                        self.assertEqual(row["open_count"], "")
                        self.assertEqual(int(row["closed_count"]), selected.counts["Closed"][i])
                        self.assertEqual(row["total_count"], row["closed_count"])
                        self.assertEqual(float(row["bin_lower"]), selected.edges[i])
                        self.assertEqual(float(row["bin_upper"]), selected.edges[i + 1])
                    self.assertEqual(sum(int(row["total_count"]) for row in rows), 1 if index == 0 else 0)

    def test_chart_legend_and_bars_follow_selected_groups(self):
        for diameter in (True, False):
            for opened, closed, groups in (
                (True, True, ["Open", "Closed"]),
                (True, False, ["Open"]),
                (False, True, ["Closed"]),
            ):
                with self.subTest(diameter=diameter, groups=groups):
                    data = self.series.distribution(
                        0, diameter=diameter, include_open=opened, include_closed=closed
                    )
                    figure = distribution_figure(self.series, data, height_mm=0.05)
                    ax = figure.axes[0]
                    legend = [text.get_text() for text in figure.legends[0].get_texts()]
                    self.assertEqual(legend, [f"{name} (1)" for name in groups])
                    self.assertIn("diameter (mm)" if diameter else "area (mm²)", ax.get_xlabel())
                    self.assertEqual([bars.get_label() for bars in ax.containers], groups)
                    for bars in ax.containers:
                        np.testing.assert_array_equal(bars.datavalues, data.counts[bars.get_label()])
                    figure.clear()

    def test_chart_exports_png_and_tiff_and_handles_empty_selections(self):
        empty = self.series.distribution(1, diameter=True, include_open=False, include_closed=True)
        figure = distribution_figure(self.series, empty, height_mm=0.1)
        self.assertEqual(figure.legends[0].get_texts()[0].get_text(), "Closed (0)")
        figure.clear()
        with TemporaryDirectory() as directory:
            for ext, fmt in ((".png", "PNG"), (".tif", "TIFF")):
                path = Path(directory) / ("histograma" + ext)
                export_slice_chart(self.series, empty, path, height_mm=0.1)
                with Image.open(path) as image:
                    self.assertEqual(image.format, fmt)
                    self.assertEqual(image.size, (2520, 1560))
                    self.assertAlmostEqual(image.info["dpi"][0], 300, places=2)
            hidden = self.series.distribution(0, diameter=True, include_open=False, include_closed=False)
            with self.assertRaises(ValueError):
                export_slice_chart(self.series, hidden, Path(directory) / "hidden.png", height_mm=0)

    def test_lossless_exports_and_source_protection(self):
        pixels = self.series.connectivity_image(0, open_color=(100, 185, 239), closed_color=None)
        image = Image.fromarray(pixels)
        with TemporaryDirectory() as directory:
            for ext in (".png", ".tif", ".tiff"):
                target = Path(directory) / ("corte" + ext)
                export_slice_image(self.series, image, target)
                with Image.open(target) as saved:
                    np.testing.assert_array_equal(np.asarray(saved), pixels)
            source = Path(directory) / "a.tif"
            image.save(source)
            series = SliceSeries(
                [str(source), *self.paths[1:]], self.segmentation, self.geometry, external_pore_ids={2, 3}
            )
            with self.assertRaises(ValueError):
                export_slice_image(series, image, source)

    def test_invalid_scales_and_ambiguous_images(self):
        for pixel, spacing in [(0, 0.1), (0.1, -1), (math.nan, 1), (1, math.inf)]:
            with self.assertRaises(ValueError):
                SliceSeries(self.paths, self.segmentation, GeometryConfig(pixel, spacing), external_pore_ids=set())
        for paths in [self.paths[:-1], self.paths + ["other/a.tif"]]:
            with self.assertRaises(ValueError):
                SliceSeries(paths, self.segmentation, self.geometry, external_pore_ids=set())


if __name__ == "__main__":
    unittest.main()
