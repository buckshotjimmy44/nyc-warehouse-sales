"""
STEP 3 — Clean, filter and calculate $/SF.

Each step is its own small function so you can test it or swap it out.
"""
from __future__ import annotations

import logging

import pandas as pd

from . import config

log = logging.getLogger(__name__)


def _to_number(s: pd.Series) -> pd.Series:
    """'$1,250,000' / '1250000' / ' - ' -> 1250000.0 / NaN"""
    cleaned = s.astype(str).str.replace(r"[$,\s]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def clean_types(df: pd.DataFrame) -> pd.DataFrame:
    """3a. Turn text columns into numbers and dates; tidy up the text."""
    df = df.copy()
    # Borough is normally a code (2/3/4); map a spelled-out name just in case.
    names = {k.upper(): v for k, v in config.BOROUGHS.items()}
    df["borough"] = df["borough"].astype(str).str.strip().str.upper().replace(names)
    for col in ["borough", "block", "lot", "zip_code", "land_sqft",
                "gross_sqft", "year_built", "sale_price"]:
        df[col] = _to_number(df[col])
    # format="mixed": Excel files give "2025-01-01 00:00:00" but PDFs give
    # "01/01/2025". Without it pandas guesses one format from the first row
    # and silently blanks out every date written the other way.
    df["sale_date"] = pd.to_datetime(df["sale_date"], format="mixed", errors="coerce")
    bad = df["sale_date"].isna().sum()
    if bad:
        log.warning("%d rows have an unreadable sale date and will be dropped", bad)
    for col in ["neighborhood", "building_class", "building_class_category",
                "address"]:
        df[col] = df[col].fillna("").astype(str).str.strip()
    df["building_class"] = df["building_class"].str.upper()
    df["neighborhood"] = df["neighborhood"].str.upper()
    return df


def drop_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """3b. Remove sales that appear in two files.

    The rolling file (last 12 months) overlaps the latest annual file, so the
    same sale can show up twice. A sale is the same parcel (borough/block/lot)
    and address selling on the same date for the same price. The address
    matters because co-op apartments in one building share a block and lot;
    the apartment number in the address is what tells them apart.
    """
    key = ["borough", "block", "lot", "address", "sale_date", "sale_price"]
    before = len(df)
    df = df.drop_duplicates(subset=key, keep="first")
    log.info("dedupe: removed %d duplicate rows", before - len(df))
    return df


def filter_date_window(df: pd.DataFrame, years: int = config.LOOKBACK_YEARS,
                       end: pd.Timestamp | None = None,
                       window: str = config.WINDOW) -> pd.DataFrame:
    """3c. Keep only sales from the last `years` years.

    The window ends at the latest sale date in the data (or `end`), so it
    follows whatever DOF has published rather than today's date.
      window="calendar": start on Jan 1, `years` years before the end year
                         (end Oct 2026 -> start Jan 1 2023).
      window="trailing": start exactly `years` years before the end date.
    """
    end = end or df["sale_date"].max()
    if window == "calendar":
        start = pd.Timestamp(year=end.year - years, month=1, day=1)
        keep = df["sale_date"].ge(start) & df["sale_date"].le(end)
    elif window == "trailing":
        start = end - pd.DateOffset(years=years)
        keep = df["sale_date"].gt(start) & df["sale_date"].le(end)
    else:
        raise ValueError(f"window must be 'calendar' or 'trailing', not {window!r}")
    log.info("date window (%s) %s to %s: kept %d of %d",
             window, start.date(), end.date(), keep.sum(), len(df))
    return df[keep]


def filter_warehouses(df: pd.DataFrame,
                      prefix: str = config.BUILDING_CLASS_PREFIX) -> pd.DataFrame:
    """3d. Keep building classes starting with 'E' (warehouses)."""
    keep = df["building_class"].str.startswith(prefix)
    log.info("building class %s*: kept %d of %d", prefix, keep.sum(), len(df))
    return df[keep]


def filter_min_price(df: pd.DataFrame,
                     minimum: float = config.MIN_SALE_PRICE) -> pd.DataFrame:
    """3e. Drop sales under the minimum price (and missing prices)."""
    keep = df["sale_price"].ge(minimum)
    log.info("price >= $%s: kept %d of %d", f"{minimum:,.0f}", keep.sum(), len(df))
    return df[keep]


def filter_unit_sales(df: pd.DataFrame) -> pd.DataFrame:
    """3f. Drop sales of single units inside a shared complex.

    Some warehouse complexes are split into units, the biggest being the
    Hunts Point Food Distribution Center (355 Food Center Drive). DOF lists
    each unit sale with the gross SF of the *whole* complex (millions of SF),
    so its $/SF comes out at well under $5 and means nothing. We spot these by
    a unit number after a comma in the address ("355 FOOD CENTER DRIVE, C24").
    """
    unit = df["address"].str.contains(r",\s*\S", regex=True, na=False)
    log.info("unit sales in shared complexes: dropped %d of %d", unit.sum(), len(df))
    return df[~unit]


def combine_portfolio_sales(df: pd.DataFrame) -> pd.DataFrame:
    """3g. Merge multi-lot deals into one sale.

    When several lots are sold together, DOF lists the *total* deal price on
    every lot. If we left that alone, a $28M three-lot deal would count as
    three $28M sales and its $/SF would be worked out on only one lot's
    floor area. Lots on the same block that sell on the same date for the
    same price are treated as one deal: the price is counted once and the
    square footage is added up across the lots. Each lot's SF is counted
    once, even if it appears on several rows.
    """
    key = ["borough", "block", "sale_date", "sale_price"]
    df = df.assign(lot=df["lot"].astype("Int64"))
    text = lambda s: "; ".join(dict.fromkeys(s.astype(str)))  # unique, in order
    agg = {col: "first" for col in df.columns
           if col not in key + ["gross_sqft", "land_sqft"]}
    agg.update(lot=text, address=text, building_class=text, source_file="first")
    out = df.groupby(key, as_index=False, dropna=False).agg(agg)
    out["parcels_in_sale"] = df.groupby(key, dropna=False)["lot"].nunique().values
    # Square footage: add up each distinct lot once
    sqft = (df.drop_duplicates(key + ["lot"])
              .groupby(key, dropna=False)[["gross_sqft", "land_sqft"]]
              .sum(min_count=1).reset_index())
    out = out.merge(sqft, on=key, how="left")
    log.info("portfolio sales: %d lots merged into %d multi-lot deals",
             out.loc[out.parcels_in_sale > 1, "parcels_in_sale"].sum(),
             (out.parcels_in_sale > 1).sum())
    return out


def add_price_per_sf(df: pd.DataFrame) -> pd.DataFrame:
    """3h. price_per_gsf = sale_price / gross_sqft, plus helper columns.

    Some records have gross square feet of 0 or blank. Dividing by those
    would give infinity or nonsense, so $/SF is left empty (NaN) there.
    Those sales stay in the CSV and in the sale count, but they are left
    out of the median.

    Helper columns:
      gsf_to_land_ratio : building SF / lot SF
      land_driven       : True when that ratio is below LAND_DRIVEN_RATIO
      size_band         : building size bucket
      warehouse_type    : E1 / E2 / E7 / E9 (first class for multi-lot deals)
    """
    df = df.copy()
    gsf = df["gross_sqft"].where(df["gross_sqft"] > 0)
    df["price_per_gsf"] = (df["sale_price"] / gsf).round(2)
    df["gsf_to_land_ratio"] = (gsf / df["land_sqft"].where(df["land_sqft"] > 0)).round(2)
    df["land_driven"] = df["gsf_to_land_ratio"] < config.LAND_DRIVEN_RATIO
    df["size_band"] = pd.cut(gsf, config.SIZE_BANDS, labels=config.SIZE_LABELS,
                             right=False).astype("string")
    df["warehouse_type"] = df["building_class"].str[:2].map(WAREHOUSE_TYPES).fillna("Other")
    df["sale_year"] = df["sale_date"].dt.year
    df["borough_name"] = df["borough"].map(
        {code: name.title() for name, code in config.BOROUGHS.items()})
    log.info("$/SF calculated for %d of %d sales (others lack gross SF); "
             "%d flagged land-driven", df["price_per_gsf"].notna().sum(), len(df),
             df["land_driven"].sum())
    return df


WAREHOUSE_TYPES = {"E1": "E1 Fireproof", "E2": "E2 Contractor's",
                   "E7": "E7 Self-storage", "E9": "E9 Miscellaneous"}


def run_all(df: pd.DataFrame, end: pd.Timestamp | None = None,
            window: str = config.WINDOW) -> pd.DataFrame:
    """Run steps 3a to 3h in order."""
    df = clean_types(df)
    df = drop_duplicates(df)
    df = filter_date_window(df, end=end, window=window)
    df = filter_warehouses(df)
    df = filter_min_price(df)
    df = filter_unit_sales(df)
    df = combine_portfolio_sales(df)
    df = add_price_per_sf(df)
    return df.sort_values(["borough", "neighborhood", "sale_date"]).reset_index(drop=True)
