import pandas as pd
import pytest

from warehouse_sales import load, summarize, transform
from tests.make_fixtures import build


@pytest.fixture
def sales(tmp_path):
    build(tmp_path)
    raw = load.load_all(sorted(tmp_path.glob("*.xlsx")))
    return transform.run_all(raw)


def test_filters(sales):
    assert sales["building_class"].str.startswith("E").all()
    assert (sales["sale_price"] >= 500_000).all()
    # 2022 sale is outside the 3-year window; duplicate removed
    assert len(sales) == 5
    assert sales.sale_date.min() > pd.Timestamp("2023-07-01")


def test_price_per_sf(sales):
    lic = sales[(sales.block == 100) & (sales.lot == "1")].iloc[0]
    assert lic.price_per_gsf == 300.0
    zero_sf = sales[(sales.block == 100) & (sales.lot == "3")].iloc[0]
    assert pd.isna(zero_sf.price_per_gsf)


def test_summary(sales):
    s = summarize.summarize(sales).set_index(["neighborhood", "sale_year"])
    lic = s.loc[("LONG ISLAND CITY", 2026)]
    assert lic.sale_count == 3 and lic.land_driven_sales == 0
    assert lic.median_price_per_gsf == 275.0   # median of 300 and 250
    assert s.loc[("MASPETH", 2025)].sale_count == 2
    assert s.loc[("MASPETH", 2025)].median_price_per_gsf == 300.0  # 200 & 400


def test_portfolio_sales_are_merged():
    df = pd.DataFrame({
        "borough": [4, 4, 4], "block": [10, 10, 99], "lot": [1, 2, 5],
        "address": ["A", "B", "C"], "building_class": ["E1", "E9", "E1"],
        "neighborhood": ["X"] * 3, "sale_date": pd.to_datetime(["2026-01-01"] * 3),
        "sale_price": [3_000_000] * 3, "gross_sqft": [5000, 1000, 6000],
        "land_sqft": [1, 1, 1], "source_file": ["f"] * 3,
    })
    out = transform.combine_portfolio_sales(df).set_index("block")
    assert len(out) == 2                     # block 99 is a separate deal
    assert out.loc[10, "gross_sqft"] == 6000 and out.loc[10, "parcels_in_sale"] == 2
    assert out.loc[10, "lot"] == "1; 2"


def test_window_modes():
    df = pd.DataFrame({"sale_date": pd.to_datetime(
        ["2022-12-31", "2023-01-01", "2023-10-31", "2023-11-01", "2026-10-22"])})
    cal = transform.filter_date_window(df, window="calendar")
    assert cal.sale_date.min() == pd.Timestamp("2023-01-01") and len(cal) == 4
    trail = transform.filter_date_window(df, window="trailing")
    assert trail.sale_date.min() == pd.Timestamp("2023-10-31") and len(trail) == 3


def test_mixed_date_formats():
    """Excel and PDF sources write dates differently; both must parse."""
    df = pd.DataFrame({c: ["1", "1"] for c in [
        "borough", "block", "lot", "zip_code", "land_sqft", "gross_sqft",
        "year_built", "sale_price", "neighborhood", "building_class",
        "building_class_category", "address"]})
    df["sale_date"] = ["2025-01-01 00:00:00", "07/23/2026"]
    out = transform.clean_types(df)
    assert list(out.sale_date) == [pd.Timestamp("2025-01-01"), pd.Timestamp("2026-07-23")]


def test_unit_sales_dropped():
    df = pd.DataFrame({"address": ["355 FOOD CENTER DRIVE, C24", "1120-1128 CLOSE AVE"]})
    assert list(transform.filter_unit_sales(df).address) == ["1120-1128 CLOSE AVE"]


def test_portfolio_counts_each_lot_sqft_once():
    df = pd.DataFrame({
        "borough": [2, 2], "block": [5, 5], "lot": [500, 500],
        "address": ["X, C24", "X, C25"], "building_class": ["E9", "E9"],
        "neighborhood": ["H"] * 2, "sale_date": pd.to_datetime(["2023-04-11"] * 2),
        "sale_price": [1_150_000] * 2, "gross_sqft": [1_598_812] * 2,
        "land_sqft": [5_799_632] * 2, "source_file": ["f"] * 2,
    })
    out = transform.combine_portfolio_sales(df)
    assert out.gross_sqft.iloc[0] == 1_598_812 and out.parcels_in_sale.iloc[0] == 1


def test_land_driven_excluded_from_headline_median():
    df = pd.DataFrame({
        "borough": [3, 3, 3], "neighborhood": ["N"] * 3, "address": ["a", "b", "c"],
        "building_class": ["E1"] * 3, "sale_date": pd.to_datetime(["2025-05-01"] * 3),
        "sale_price": [1_000_000, 2_000_000, 9_000_000],
        "gross_sqft": [10_000, 10_000, 1_000],          # third: tiny building...
        "land_sqft": [10_000, 10_000, 40_000],          # ...on a big lot
    })
    s = summarize.summarize(transform.add_price_per_sf(df)).iloc[0]
    assert s.sale_count == 3 and s.land_driven_sales == 1
    assert s.median_price_per_gsf == 150          # median of 100 and 200
    assert s.median_price_per_gsf_all == 200      # median of 100, 200, 9000


def test_geocode_lot_then_block_fallback():
    from warehouse_sales import geocode
    coords = pd.DataFrame({"borough": [3, 3, 3], "block": [10, 10, 20], "lot": [1, 3, 5],
                           "lat": [40.0, 40.2, 41.0], "lon": [-73.0, -73.2, -74.0]})
    sales = pd.DataFrame({"borough": [3, 3, 3], "block": [10, 10, 99],
                          "lot": ["1", "7; 8", "1"]})
    out = geocode.add_coordinates(sales, coords)
    assert list(out.location_precision[:2]) == ["lot", "block"]
    assert out.lat[1] == pytest.approx(40.1)        # center of block 10
    assert pd.isna(out.lat[2])                      # block 99 unknown
