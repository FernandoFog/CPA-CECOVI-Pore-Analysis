"""Exploración de los cortes y sus distribuciones de poros por altura."""

import math
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from PIL import Image, ImageColor, ImageTk

from backend_poros.charts import CLOSED_COLOR, OPEN_COLOR, draw_distribution
from backend_poros.export import export_slice_chart, export_slice_csv, export_slice_image
from backend_poros.image_processing import read_rgb
from backend_poros.results import SliceSeries


PANEL = "#282b30"
MUTED = "#b8c1ca"


class ImageAnalysisWindow(ctk.CTkToplevel):
    def __init__(self, parent, series: SliceSeries, initial_index: int = 0):
        super().__init__(parent)
        self.title("Image Analysis")
        self.geometry("1100x720")
        self.minsize(800, 540)
        self.series = series
        self.index = None
        self._pending = None
        self._image = None

        self.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        self.grid_rowconfigure(1, weight=1)
        self._build_navigation()
        self._build_image_panel()
        self._build_chart_panel()
        self._show_height(series.bounds_mm(initial_index)[0])
        self.lift()

    def _build_navigation(self):
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", padx=22, pady=(16, 12))
        bar.grid_columnconfigure(1, weight=1)
        total = f"{self.series.height_mm:.12g} mm"
        n = len(self.series.paths)
        slices = "1 slice" if n == 1 else f"{n:,} slices"
        ctk.CTkLabel(
            bar, text=f"Sample height   {total}", font=ctk.CTkFont(size=21, weight="bold")
        ).grid(row=0, column=0, columnspan=2, sticky="w")
        ctk.CTkLabel(
            bar, text=f"{slices}    ·    {self.series.pixel_mm:g} mm/px",
            text_color=MUTED,
        ).grid(row=1, column=0, columnspan=2, sticky="w")

        controls = ctk.CTkFrame(bar, fg_color="transparent")
        controls.grid(row=0, column=2, rowspan=2, sticky="e")
        ctk.CTkLabel(controls, text="Height (mm)").pack(side="left", padx=(0, 10))
        self.height_var = tk.StringVar(master=self)
        self.height_entry = ctk.CTkEntry(controls, textvariable=self.height_var, width=108, height=32)
        self.height_entry.pack(side="left")
        self.height_entry.bind("<Return>", self._go_to_height)
        ctk.CTkButton(
            controls, text="Go", width=54, height=32, command=self._go_to_height
        ).pack(side="left", padx=(8, 0))

        track = ctk.CTkFrame(bar, fg_color="transparent")
        track.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        ctk.CTkLabel(track, text="0 mm", text_color=MUTED).pack(side="left")
        ctk.CTkLabel(track, text=total, text_color=MUTED).pack(side="right")
        self.slider = ctk.CTkSlider(
            track, from_=0, to=self.series.height_mm, command=self._on_slide
        )
        self.slider.pack(side="left", expand=True, fill="x", padx=12)

    def _build_image_panel(self):
        panel = ctk.CTkFrame(self, fg_color=PANEL)
        panel.grid(row=1, column=0, sticky="nsew", padx=(18, 7), pady=(0, 18))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(2, weight=1)
        self.slice_label = ctk.CTkLabel(panel, text="", font=ctk.CTkFont(size=16, weight="bold"))
        self.slice_label.grid(row=0, column=0, sticky="w", padx=16, pady=14)
        self.previous = ctk.CTkButton(
            panel, text="Previous", width=74, command=lambda: self._step(-1)
        )
        self.previous.grid(row=0, column=1, padx=(0, 6))
        self.next_button = ctk.CTkButton(
            panel, text="Next", width=60, command=lambda: self._step(1)
        )
        self.next_button.grid(row=0, column=2, padx=(0, 16))

        self.image_mode = ctk.CTkSegmentedButton(
            panel, values=["Original", "Binarized"], command=self._show_image
        )
        self.image_mode.set("Original")
        self.image_mode.grid(row=1, column=0, columnspan=3, pady=(0, 10))

        self.image_canvas = tk.Canvas(panel, width=1, height=1, bg="#131518", highlightthickness=0)
        self.image_canvas.grid(row=2, column=0, columnspan=3, sticky="nsew", padx=14)
        self.image_canvas.bind("<Configure>", self._draw_image)
        self.file_label = ctk.CTkLabel(panel, text="", text_color=MUTED)
        self.file_label.grid(row=3, column=0, columnspan=3, sticky="ew", padx=12, pady=10)
        self.export_image_button = ctk.CTkButton(
            panel, text="Export Image", command=self._export_image
        )
        self.export_image_button.grid(row=4, column=0, columnspan=3, pady=(0, 14))

    def _build_chart_panel(self):
        panel = ctk.CTkFrame(self, fg_color=PANEL)
        panel.grid(row=1, column=1, sticky="nsew", padx=(7, 18), pady=(0, 18))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            panel, text="Pore size distribution", font=ctk.CTkFont(size=16, weight="bold")
        ).grid(row=0, column=0, sticky="w", padx=(16, 4), pady=14)
        self.metric = ctk.CTkSegmentedButton(
            panel, values=["Diameter", "Area"], command=self._draw_chart
        )
        self.metric.set("Diameter")
        self.metric.grid(row=0, column=1, padx=(0, 16))

        filters = ctk.CTkFrame(panel, fg_color="transparent")
        filters.grid(row=1, column=0, columnspan=2, pady=(0, 10))
        self.open_check = self._filter_checkbox(filters, "Open", OPEN_COLOR)
        self.closed_check = self._filter_checkbox(filters, "Closed", CLOSED_COLOR)

        figure = Figure(figsize=(4, 3), dpi=100, facecolor=PANEL)
        figure.subplots_adjust(left=0.19, bottom=0.23, right=0.95, top=0.95)
        self.ax = figure.add_subplot()
        self.chart = FigureCanvasTkAgg(figure, master=panel)
        self.chart.get_tk_widget().grid(row=2, column=0, columnspan=2, sticky="nsew")
        self.stats = ctk.CTkLabel(panel, text="", text_color=MUTED)
        self.stats.grid(row=3, column=0, columnspan=2, pady=10)
        exports = ctk.CTkFrame(panel, fg_color="transparent")
        exports.grid(row=4, column=0, columnspan=2, pady=(0, 14))
        self.csv_type = ctk.CTkOptionMenu(exports, width=134, values=["Individual pores", "Histogram"])
        self.csv_type.pack(side="left", padx=(0, 10))
        self.export_csv_button = ctk.CTkButton(
            exports, text="Export CSV", width=94, command=self._export_csv
        )
        self.export_csv_button.pack(side="left")
        self.export_chart_button = ctk.CTkButton(
            exports, text="Export Chart", width=105, command=lambda: self._export_image(chart=True)
        )
        self.export_chart_button.pack(side="left", padx=(12, 0))
        self.chart.mpl_connect("motion_notify_event", self._show_bin_counts)
        self.chart.mpl_connect("figure_leave_event", self._show_bin_counts)

    def _filter_checkbox(self, parent, label, color):
        checkbox = ctk.CTkCheckBox(
            parent, text=label, text_color=color, fg_color=color, border_color=color,
            checkmark_color=PANEL, checkbox_width=19, checkbox_height=19,
            border_width=2, height=28, hover=False,
            command=self._on_filter_change,
        )
        checkbox.select()
        checkbox.pack(side="left", padx=12)
        return checkbox

    def _on_filter_change(self):
        if self.image_mode.get() == "Binarized":
            self._show_image("Binarized")
        self._draw_chart(self.metric.get())

    def _export_name(self, kind):
        stem = Path(self.series.paths[self.index]).stem
        if kind == "original":
            return f"{stem}_original"
        groups = "_".join(self._distribution.counts).lower()
        return f"{stem}_{kind}_{groups}"

    def _export_image(self, *, chart=False):
        if self._pending is not None:
            self._show_height(self._target)
        image = self._image
        distribution = self._distribution
        height_mm = self._height_mm
        if chart:
            title = "Export Chart"
            kind = "diameter_chart" if distribution.diameter else "area_chart"
        else:
            if image is None:
                return
            title = "Export Image"
            kind = self.image_mode.get().lower()
        path = filedialog.asksaveasfilename(
            parent=self, title=title, defaultextension=".png",
            initialfile=self._export_name(kind),
            filetypes=[("PNG", "*.png"), ("TIFF", "*.tif *.tiff")],
        )
        if not path:
            return
        try:
            if chart:
                export_slice_chart(self.series, distribution, path, height_mm=height_mm)
            else:
                export_slice_image(self.series, image, path)
        except (OSError, ValueError) as exc:
            messagebox.showerror(title, str(exc), parent=self)
        else:
            messagebox.showinfo(title, f"Image saved to\n{path}", parent=self)

    def _export_csv(self):
        if self._pending is not None:
            self._show_height(self._target)
        distribution = self._distribution
        height_mm = self._height_mm
        histogram = self.csv_type.get() == "Histogram"
        kind = f"{self.metric.get().lower()}_histogram" if histogram else "pores"
        path = filedialog.asksaveasfilename(
            parent=self, title="Export CSV", defaultextension=".csv",
            initialfile=self._export_name(kind), filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return
        try:
            export_slice_csv(
                self.series, distribution, path, height_mm=height_mm, histogram=histogram
            )
        except (OSError, ValueError) as exc:
            messagebox.showerror("Export CSV", str(exc), parent=self)
        else:
            messagebox.showinfo("Export CSV", f"CSV saved to\n{path}", parent=self)

    def _go_to_height(self, event=None):
        try:
            height = float(self.height_var.get().strip().replace(",", "."))
            self.series.index_at_height(height)
        except ValueError:
            messagebox.showwarning(
                "Height", f"Enter a height between 0 and {self.series.height_mm:.12g} mm.",
                parent=self,
            )
            self.height_entry.focus_set()
            self.height_entry.select_range(0, "end")
            return
        self._show_height(height)

    def _on_slide(self, height):
        # Agrupar los eventos al arrastrar para no decodificar cada TIFF intermedio.
        precision = max(2, 2 - math.floor(math.log10(self.series.step_mm)))
        self._target = height if height == self.series.height_mm else min(
            round(height, precision), self.series.height_mm
        )
        if self._pending is None:
            self._pending = self.after(32, self._slide_to_target)

    def _slide_to_target(self):
        self._pending = None
        self._show_height(self._target)

    def _step(self, delta):
        start, _ = self.series.bounds_mm(self.index + delta)
        self._show_height(start)

    def _show_height(self, height):
        if self._pending is not None:
            self.after_cancel(self._pending)
            self._pending = None
        index = self.series.index_at_height(height)
        self._height_mm = height
        self.height_var.set(f"{height:.12g}")
        self.slider.set(height)
        if index == self.index:
            return
        self.index = index
        total = len(self.series.paths)
        self.previous.configure(state="normal" if index > 0 else "disabled")
        self.next_button.configure(state="normal" if index < total - 1 else "disabled")
        self.slice_label.configure(text=f"Slice {index + 1:,} of {total:,}")
        start, end = self.series.bounds_mm(index)
        path = self.series.paths[index]
        self.file_label.configure(text=f"{Path(path).name}    ·    {start:.12g}–{end:.12g} mm")
        self._show_image(self.image_mode.get())
        self._draw_chart(self.metric.get())

    def _show_image(self, mode):
        if mode == "Binarized":
            rgb = self.series.connectivity_image(
                self.index,
                open_color=ImageColor.getrgb(OPEN_COLOR) if self.open_check.get() else None,
                closed_color=ImageColor.getrgb(CLOSED_COLOR) if self.closed_check.get() else None,
            )
            self._image = Image.fromarray(rgb)
        else:
            try:
                rgb = read_rgb(self.series.paths[self.index])
                self._image = Image.fromarray(rgb) if rgb is not None else None
            except OSError:
                self._image = None
        can_save = self._image is not None and (
            mode == "Original" or self.open_check.get() or self.closed_check.get()
        )
        self.export_image_button.configure(state="normal" if can_save else "disabled")
        self._draw_image()

    def _draw_image(self, event=None):
        canvas = self.image_canvas
        width, height = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        if self._image is None:
            canvas.create_text(width / 2, height / 2, text="Image unavailable", fill=MUTED)
            return
        if min(width, height) <= 1:
            return
        scale = min(width / self._image.width, height / self._image.height)
        size = tuple(max(1, round(v * scale)) for v in self._image.size)
        binary = self.image_mode.get() == "Binarized"
        resampling = Image.Resampling.NEAREST if binary else Image.Resampling.BILINEAR
        resized = self._image.resize(size, resampling)
        self._photo = ImageTk.PhotoImage(resized, master=canvas)
        canvas.create_image(width / 2, height / 2, image=self._photo)

    def _draw_chart(self, metric):
        diameter = metric == "Diameter"
        self._distribution = self.series.distribution(
            self.index, diameter=diameter,
            include_open=bool(self.open_check.get()), include_closed=bool(self.closed_check.get()),
        )
        data = self._distribution
        self.open_check.configure(text=f"Open ({data.n_open:,})")
        self.closed_check.configure(text=f"Closed ({data.n_closed:,})")
        for button in (self.export_csv_button, self.export_chart_button):
            button.configure(state="normal" if data.counts else "disabled")

        ax = self.ax
        ax.clear()
        ax.set_facecolor(PANEL)
        visible = data.values
        if not visible.size:
            ax.set_axis_off()
            if not data.counts:
                message = "Select Open or Closed to show pores"
            elif len(data.counts) == 1:
                message = f"No {next(iter(data.counts)).lower()} pores in this slice"
            else:
                message = "No pores detected in this slice"
            ax.text(0.5, 0.5, message, ha="center", va="center", color=MUTED)
            self._summary = "0 pores" if data.counts else ""
        else:
            ax.set_axis_on()
            self._unit = "mm" if diameter else "mm²"
            draw_distribution(ax, data)
            count = "1 pore" if visible.size == 1 else f"{visible.size:,} pores"
            self._summary = (
                f"{count}    ·    Mean {visible.mean():.4g} {self._unit}"
                f"    ·    Max {visible.max():.4g} {self._unit}"
            )
        self.stats.configure(text=self._summary)
        self.chart.draw_idle()

    def _show_bin_counts(self, event):
        """Al pasar el cursor, mostrar también los recuentos de las barras más bajas."""
        text = self._summary
        if self._distribution.values.size and event.name == "motion_notify_event" and event.inaxes is self.ax:
            edges = self._distribution.edges
            i = int(np.searchsorted(edges, event.xdata, side="right")) - 1
            i = max(0, min(i, len(edges) - 2))
            counts = "    ·    ".join(
                f"{name} {values[i]:,}" for name, values in self._distribution.counts.items()
            )
            text = f"{edges[i]:.3g}–{edges[i + 1]:.3g} {self._unit}    ·    {counts}"
        if self.stats.cget("text") != text:
            self.stats.configure(text=text)
