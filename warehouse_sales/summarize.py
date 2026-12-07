"""
STEP 4 — Summarize.

For each group (e.g. borough / neighborhood / sale year) we report:
  * sale_count              : all warehouse sales >= $500k
  * land_driven_sales       : how many of those are land-driven (see config)
  * median_price_per_gsf    : median $/SF of the *building* sales, i.e.
                              leaving out land-driven sales. This is the
                              headline number.
  * median_price_per_gsf_all: median $/SF of every sale with usable SF, for
                              comparison
  * median_sale_price       : median deal size

We use the median, not the mean, because a handful of odd deals (a sale
with tiny listed SF, or a portfolio price repeated on every lot) can drag an
average a long way. The median is the middle value, so outliers barely move it.
"""
from __future__ import annotations

import pandas as pd


def summarize(df: pd.DataFrame,
              by: tuple[str, ...] = ("borough_name", "neighborhood", "sale_year")
              ) -> pd.DataFrame:
    by = list(by)
    building = df[~df["land_driven"]]
    out = df.groupby(by).agg(
        sale_count=("sale_price", "size"),
        land_driven_sales=("land_driven", "sum"),
        median_price_per_gsf_all=("price_per_gsf", "median"),
        median_sale_price=("sale_price", "median"),
    )
    out["median_price_per_gsf"] = building.groupby(by)["price_per_gsf"].median()
    out = out[["sale_count", "land_driven_sales", "median_price_per_gsf",
               "median_price_per_gsf_all", "median_sale_price"]]
    return (out.round({"median_price_per_gsf": 0, "median_price_per_gsf_all": 0,
                       "median_sale_price": 0})
               .reset_index())


def pivot_median(summary: pd.DataFrame) -> pd.DataFrame:
    """Wide view: one row per neighborhood, one column per year."""
    wide = summary.pivot_table(index=["borough_name", "neighborhood"],
                               columns="sale_year",
                               values=["median_price_per_gsf", "sale_count"])
    # Flatten ("sale_count", 2024) -> "2024_sale_count", grouped by year
    wide = wide.sort_index(axis=1, level=1)
    wide.columns = [f"{year}_{metric}" for metric, year in wide.columns]
    return wide.reset_index()


def all_summaries(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Every summary table we write, keyed by output file name."""
    nbhd = summarize(df)
    return {
        "summary_by_neighborhood_year.csv": nbhd,
        "summary_wide.csv": pivot_median(nbhd),
        "summary_by_borough_year.csv": summarize(df, ("borough_name", "sale_year")),
        "summary_by_type.csv": summarize(df, ("borough_name", "warehouse_type")),
        "summary_by_size.csv": summarize(df, ("borough_name", "size_band")),
        # Neighborhoods over the whole period: the "most active submarkets" view
        "summary_by_neighborhood.csv": summarize(df, ("borough_name", "neighborhood"))
                                       .sort_values("sale_count", ascending=False),
    }
