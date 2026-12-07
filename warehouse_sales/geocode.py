"""
STEP 3i (optional): put each sale on the map.

DOF's sales spreadsheets have addresses but no coordinates. NYC Open Data
publishes the same sales ("NYC Citywide Annualized Calendar Sales Update")
with latitude and longitude for each lot. Download that CSV and save it as
data/raw/nyc_sales_coordinates.csv; it can be the full unfiltered file.

A lot's location doesn't change, so a sale of the same lot in any year tells
us where it is. Each sale gets:
  * location_precision = "lot"   : this exact lot appears in the file
  * location_precision = "block" : the lot never sold in the file's years, so
                                   we use the center of its block, averaged from
                                   the block's other lots (typically within
                                   ~100 m; NYC blocks are small)
  * blank                        : nothing on that block either; not mapped
"""
from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd

from . import config

log = logging.getLogger(__name__)
COORDS_FILE = Path(config.RAW_DIR) / "nyc_sales_coordinates.csv"


def load_lot_coordinates(path: Path) -> pd.DataFrame:
    """One row per (borough, block, lot) with a latitude and longitude."""
    cols = ["BOROUGH", "BLOCK", "LOT", "Latitude", "Longitude"]
    df = pd.read_csv(path, usecols=cols, dtype=str).dropna()
    df.columns = ["borough", "block", "lot", "lat", "lon"]
    df = df.apply(pd.to_numeric, errors="coerce").dropna()
    df = df[df["borough"].isin(list(config.BOROUGHS.values()))]
    return df.groupby(["borough", "block", "lot"], as_index=False)[["lat", "lon"]].first()


def add_coordinates(sales: pd.DataFrame, coords: pd.DataFrame) -> pd.DataFrame:
    sales = sales.copy()
    lots = coords.set_index(["borough", "block", "lot"])
    blocks = coords.groupby(["borough", "block"])[["lat", "lon"]].mean()

    def locate(row):
        # Multi-lot deals list several lots ("56; 60; 62"): use the first found
        for lot in str(row["lot"]).split("; "):
            key = (row["borough"], row["block"], int(float(lot)))
            if key in lots.index:
                lat, lon = lots.loc[key, ["lat", "lon"]]
                return pd.Series([lat, lon, "lot"])
        key = (row["borough"], row["block"])
        if key in blocks.index:
            lat, lon = blocks.loc[key, ["lat", "lon"]]
            return pd.Series([lat, lon, "block"])
        return pd.Series([None, None, None])

    sales[["lat", "lon", "location_precision"]] = sales.apply(locate, axis=1)
    counts = sales["location_precision"].value_counts(dropna=False).to_dict()
    log.info("geocode: %s", ", ".join(
        f"{'not found' if pd.isna(k) else k}={v}" for k, v in counts.items()))
    return sales


def _title(s: pd.Series) -> pd.Series:
    """'449 E 182ND STREET' -> '449 E 182nd Street' (title case, ordinals kept)."""
    return s.str.title().str.replace(r"(\d)(St|Nd|Rd|Th)\b",
                                     lambda m: m.group(1) + m.group(2).lower(), regex=True)


def export_map_data(sales: pd.DataFrame, path: Path) -> None:
    """Write the mapped sales as a compact JSON array for docs/map/."""
    m = sales[sales["lat"].notna()]
    rows = pd.DataFrame({
        "b": m["borough_name"], "n": _title(m["neighborhood"]),
        "a": _title(m["address"]), "d": m["sale_date"].dt.strftime("%Y-%m-%d"),
        "p": m["sale_price"].astype("int64"), "sf": m["gross_sqft"].fillna(0).astype("int64"),
        "ppsf": m["price_per_gsf"].round(0), "t": m["warehouse_type"],
        "sz": m["size_band"], "ld": m["land_driven"].astype(bool),
        "pc": m["parcels_in_sale"].astype(int), "yb": m["year_built"].fillna(0).astype(int),
        "lat": m["lat"].round(5), "lon": m["lon"].round(5),
        "loc": m["location_precision"],
    })
    path.parent.mkdir(parents=True, exist_ok=True)
    records = rows.to_json(orient="records", lines=True).strip().split("\n")
    path.write_text("[\n" + ",\n".join(records) + "\n]\n")
    log.info("map data: %d sales -> %s", len(rows), path)
