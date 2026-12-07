"""
STEP 6 (optional): charts for the README.

Static PNGs, so they show on GitHub. Each borough keeps the same color in
every chart (Bronx blue, Brooklyn orange, Queens aqua). Every series is also
labeled with text, so the charts can be read without telling colors apart.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files, no window
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

COLORS = {"Bronx": "#257de0", "Brooklyn": "#f47230", "Queens": "#00b894"}
TEXT, TEXT_2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "axes.titlecolor": TEXT,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "xtick.major.size": 0,
    "ytick.major.size": 0, "figure.facecolor": "white", "axes.facecolor": "white",
    "legend.frameon": False,
})


def _dollars(ax, axis="y"):
    fmt = matplotlib.ticker.StrMethodFormatter("${x:,.0f}")
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_formatter(fmt)


def _subtitle(fig, ax, text):
    ax.text(0, 1.02, text, transform=ax.transAxes, color=TEXT_2, fontsize=9.5, va="bottom")


def _source(fig, text="Source: NYC Dept. of Finance sales data. Warehouse (class E) sales "
                      "$500k+, excluding land-driven sales."):
    fig.text(0.01, 0.01, text, color=TEXT_2, fontsize=8)


def price_trend(by_year: pd.DataFrame, path: Path, last_label: str):
    """Line chart: median $/SF by borough and year."""
    fig, ax = plt.subplots(figsize=(8, 4.6))
    years = sorted(by_year.sale_year.unique())
    for boro, g in by_year.groupby("borough_name"):
        g = g.sort_values("sale_year")
        ax.plot(g.sale_year, g.median_price_per_gsf, color=COLORS[boro], lw=2.2,
                marker="o", ms=7, mec="white", mew=1.5, label=boro, zorder=3)
        end = g.iloc[-1]
        ax.annotate(f"{boro}  ${end.median_price_per_gsf:,.0f}",
                    (end.sale_year, end.median_price_per_gsf), xytext=(10, 0),
                    textcoords="offset points", va="center", color=TEXT, fontsize=10)
    ax.set_xticks(years, [str(y) if y != years[-1] else f"{y}\n({last_label})" for y in years])
    ax.set_xlim(years[0] - 0.25, years[-1] + 0.9)
    ax.set_ylim(0, by_year.median_price_per_gsf.max() * 1.18)
    _dollars(ax)
    ax.set_title("Median warehouse price per square foot", pad=26)
    _subtitle(fig, ax, "Brooklyn has rebounded since 2024; the Bronx remains the value market")
    ax.legend(loc="lower left", ncol=3)
    _source(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def top_submarkets(by_nbhd: pd.DataFrame, path: Path, n: int = 12):
    """Horizontal bars: the most active neighborhoods, ranked by median $/SF."""
    top = by_nbhd.nlargest(n, "sale_count").sort_values("median_price_per_gsf")
    fig, ax = plt.subplots(figsize=(8, 5.6))
    labels = [nb.title().replace("/", " / ") for nb in top.neighborhood]
    bars = ax.barh(labels, top.median_price_per_gsf, height=0.68,
                   color=[COLORS[b] for b in top.borough_name], zorder=3)
    for bar, (_, r) in zip(bars, top.iterrows()):
        ax.text(bar.get_width() + 8, bar.get_y() + bar.get_height() / 2,
                f"${r.median_price_per_gsf:,.0f}  ·  {r.sale_count} sales",
                va="center", color=TEXT, fontsize=9)
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)
    ax.set_xlim(0, top.median_price_per_gsf.max() * 1.32)
    _dollars(ax, "x")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in COLORS.values()]
    ax.legend(handles, COLORS.keys(), loc="lower right")
    ax.set_title(f"The {n} most active warehouse submarkets", pad=26)
    _subtitle(fig, ax, "Median $/SF, Jan 2023 – Oct 2026; bar label shows number of sales")
    _source(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def size_premium(by_size: pd.DataFrame, path: Path, order: list[str]):
    """Grouped bars: median $/SF by building size band and borough."""
    fig, ax = plt.subplots(figsize=(8, 4.6))
    boros = list(COLORS)
    width, gap = 0.26, 0.02
    for i, boro in enumerate(boros):
        g = by_size[by_size.borough_name == boro].set_index("size_band").reindex(order)
        xs = [j + (i - 1) * (width + gap) for j in range(len(order))]
        bars = ax.bar(xs, g.median_price_per_gsf, width, color=COLORS[boro],
                      label=boro, zorder=3)
        for bar, v in zip(bars, g.median_price_per_gsf):
            ax.text(bar.get_x() + bar.get_width() / 2, v + 8, f"${v:,.0f}",
                    ha="center", va="bottom", color=TEXT, fontsize=8.5)
    ax.set_xticks(range(len(order)), order)
    ax.set_ylim(0, by_size.median_price_per_gsf.max() * 1.18)
    _dollars(ax)
    ax.legend(loc="upper right", ncol=3)
    ax.set_title("Smaller buildings command a premium per square foot", pad=26)
    _subtitle(fig, ax, "Median $/SF by building size (gross SF), Jan 2023 – Oct 2026")
    _source(fig)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def make_all(tables: dict[str, pd.DataFrame], out_dir: Path, last_label: str,
             size_order: list[str]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / "price_trend.png", out_dir / "top_submarkets.png",
             out_dir / "size_premium.png"]
    price_trend(tables["summary_by_borough_year.csv"], paths[0], last_label)
    top_submarkets(tables["summary_by_neighborhood.csv"], paths[1])
    size_premium(tables["summary_by_size.csv"], paths[2], size_order)
    return paths
