"""Gráfico de distribución compartido por la ventana y la exportación sin Tk."""

from pathlib import Path

import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator

from .results import SliceDistribution, SliceSeries


OPEN_COLOR = "#64b9ef"
CLOSED_COLOR = "#ffb35a"
GROUP_COLORS = {"Open": OPEN_COLOR, "Closed": CLOSED_COLOR}


def draw_distribution(ax: Axes, data: SliceDistribution, *, dark: bool = True) -> None:
    """Usa los intervalos y recuentos del corte, sin recalcular la segmentación."""
    text_color = "#b8c1ca" if dark else "#263a4e"
    grid_color = "#444a52" if dark else "#dce4eb"
    edges = data.edges
    ax.set_xscale("log")
    bottom = np.zeros(len(edges) - 1, dtype=int)
    widths = np.diff(edges)
    for name, counts in data.counts.items():
        ax.bar(
            edges[:-1] + 0.05 * widths, counts, width=0.9 * widths, bottom=bottom,
            align="edge", color=GROUP_COLORS[name], label=name, linewidth=0,
        )
        bottom = bottom + counts

    ax.set_xlim(edges[0], edges[-1])
    subs = (1, 2, 5) if len(edges) <= 17 else (1, 3) if len(edges) <= 29 else (1,)
    ax.xaxis.set_major_locator(LogLocator(subs=subs, numticks=20))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:g}"))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=6, integer=True))
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=grid_color, linewidth=0.7)
    ax.spines[:].set_visible(False)
    ax.tick_params(colors=text_color, which="both", labelsize=9)
    label = "Equivalent diameter (mm)" if data.diameter else "Pore area (mm²)"
    ax.set_xlabel(f"{label}  ·  log scale", color=text_color, labelpad=8)
    ax.set_ylabel("Pore count", color=text_color, labelpad=6)
    if not data.values.size:
        ax.set_ylim(0, 1)
        ax.text(
            0.5, 0.5, "No pores match the selected filters in this slice",
            ha="center", va="center", color=text_color, transform=ax.transAxes,
        )


def distribution_figure(
    series: SliceSeries, data: SliceDistribution, *, height_mm: float
) -> Figure:
    """Prepara una figura independiente con la leyenda de los grupos seleccionados."""
    if not data.counts:
        raise ValueError("Select Open or Closed before exporting.")
    if series.index_at_height(height_mm) != data.index:
        raise ValueError("The selected height does not match the slice.")

    figure = Figure(figsize=(8.4, 5.2), facecolor="white")
    ax = figure.add_axes((0.11, 0.15, 0.845, 0.62), facecolor="white")
    draw_distribution(ax, data, dark=False)
    figure.text(
        0.055, 0.91, "Pore size distribution", fontsize=17, weight="bold",
        color="#172e43", va="center",
    )
    filename = Path(series.paths[data.index]).name
    if len(filename) > 42:
        filename = f"{filename[:20]}…{filename[-20:]}"
    figure.text(
        0.055, 0.835,
        f"{filename}    ·    Slice {data.index + 1} of {len(series.paths)}"
        f"    ·    Height {height_mm:.12g} mm",
        fontsize=10, color="#51677a", va="center", parse_math=False,
    )
    figure.legend(
        handles=ax.containers,
        labels=[f"{name} ({counts.sum():,})" for name, counts in data.counts.items()],
        loc="center right", bbox_to_anchor=(0.965, 0.91), ncols=len(data.counts),
        frameon=False, fontsize=10, labelcolor="#263a4e", columnspacing=1.25,
        handlelength=1.4, handletextpad=0.5,
    )
    return figure
