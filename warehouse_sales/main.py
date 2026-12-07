"""
Run the whole pipeline:

    python -m warehouse_sales.main

Options:
    --refresh       re-download files even if they are already in data/raw/
    --skip-download use whatever is already in data/raw/ (.xlsx, .xls or .pdf)
    --end-date      end the window on this date (default: latest sale)
    --window        "calendar" (default: whole years 2023-2025 + 2026 to date)
                    or "trailing" (exactly 36 months back from the end date)
"""
from __future__ import annotations

import argparse
import logging
from datetime import date
from pathlib import Path

import pandas as pd

from . import config, download, geocode, load, summarize, transform


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--skip-download", action="store_true")
    ap.add_argument("--end-date", type=pd.Timestamp)
    ap.add_argument("--window", choices=["calendar", "trailing"], default=config.WINDOW)
    ap.add_argument("--raw-dir", default=config.RAW_DIR)
    ap.add_argument("--out-dir", default=config.OUTPUT_DIR)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    # STEP 1: download. The rolling file covers the latest 12 months; annual
    # files cover earlier calendar years. Going back LOOKBACK_YEARS + 1 years
    # makes sure the start of the window is covered (it can fall mid-year).
    this_year = date.today().year
    years = list(range(this_year - config.LOOKBACK_YEARS - 1, this_year))
    if args.skip_download:
        paths = sorted(p for p in Path(args.raw_dir).iterdir()
                       if p.suffix.lower() in (".xlsx", ".xls", ".pdf"))
    else:
        paths = download.download_all(years, args.raw_dir, args.refresh)

    # STEP 2: load and stack all files
    raw = load.load_all(paths)

    # STEP 3: clean, dedupe, filter, compute $/SF
    sales = transform.run_all(raw, end=args.end_date, window=args.window)

    # STEP 3i: coordinates for the map (only if the Open Data file is present)
    coords_file = Path(args.raw_dir) / geocode.COORDS_FILE.name
    if coords_file.exists():
        sales = geocode.add_coordinates(sales, geocode.load_lot_coordinates(coords_file))
    else:
        print(f"{coords_file} not found: skipping map coordinates")

    # STEP 4: summarize
    tables = summarize.all_summaries(sales)
    summary = tables["summary_by_neighborhood_year.csv"]

    # STEP 5: write outputs
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    cols = ["borough_name", "neighborhood", "sale_year", "sale_date", "address",
            "zip_code", "block", "lot", "building_class", "building_class_category",
            "year_built", "parcels_in_sale", "land_sqft", "gross_sqft", "sale_price",
            "price_per_gsf", "gsf_to_land_ratio", "land_driven", "size_band",
            "warehouse_type", "source_file"]
    cols += [c for c in ("lat", "lon", "location_precision") if c in sales]
    sales[cols].to_csv(out / "warehouse_sales.csv", index=False,
                       date_format="%Y-%m-%d")
    for name, table in tables.items():
        table.to_csv(out / name, index=False)

    if "lat" in sales:
        geocode.export_map_data(sales, Path("docs/map/sales.json"))

    # STEP 6: charts for the README (skipped if matplotlib isn't installed)
    try:
        from . import charts
    except ImportError:
        print("matplotlib not installed: skipping charts")
    else:
        end = sales.sale_date.max()
        last = "Jan–Dec" if end.month == 12 else f"Jan–{end:%b}"
        for p in charts.make_all(tables, Path("docs/charts"), last, config.SIZE_LABELS):
            print(f"chart: {p}")

    print(f"\n{len(sales):,} warehouse sales written to {out}/warehouse_sales.csv")
    print(f"Window: {sales.sale_date.min().date()} to {sales.sale_date.max().date()}\n")
    with pd.option_context("display.max_rows", 500, "display.width", 140):
        print(tables["summary_by_borough_year.csv"].to_string(index=False))


if __name__ == "__main__":
    main()
