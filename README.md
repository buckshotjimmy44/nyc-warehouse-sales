# Outer-Borough Warehouse Sales: Bronx, Brooklyn & Queens, 2023 – 2026

An analysis of every warehouse sale (NYC building class E) of $500,000 or
more in the Bronx, Brooklyn and Queens from January 2023 through October 2026,
built from NYC Department of Finance (DOF) sales records. The Python pipeline
loads, cleans and deduplicates the raw files and turns them into pricing
metrics by borough, neighborhood, warehouse type and building size.

**492 sales · $4.6 billion in volume · 3 boroughs · 45 months**

## Key findings

- **Brooklyn has rebounded.** The median price dipped to $371/SF in 2024,
  then rose to $549 in 2025 and $588 in 2026 to date. Even leaving out the
  January 2026 self-storage portfolio (below), Brooklyn is at $510/SF, 37%
  above its 2024 low.
- **Queens is the steady market.** Its median has held between $452 and
  $509/SF every year. Long Island City is the most active submarket in the
  study: 45 sales at a $509/SF median.
- **The Bronx is the value market.** At $304 – 409/SF, it trades at roughly
  a third below Brooklyn and Queens. Mott Haven / Port Morris is its most
  active submarket.
- **Smaller buildings sell at a premium per SF.** Under 10,000 SF, Brooklyn
  warehouses sold at a $542/SF median; above 50,000 SF, at $333/SF. The same
  pattern holds in every borough. Owner-users compete for small buildings,
  and large ones need bigger checks and draw fewer buyers.
- **2026 is the biggest year by volume, driven by one portfolio.** Ten
  self-storage facilities (about 1.0 million SF across Brooklyn and Queens)
  all recorded on January 22, 2026, for a combined **$692 million**, about
  $690/SF blended. That's almost certainly a single portfolio deal, with the
  price allocated property by property. Leaving it out, 2026 volume is
  $908 million through October, in line with the roughly $1 billion of each
  earlier year.

## Interactive map

[![3D map of warehouse sales with a deal card open](docs/charts/map_preview.png)](docs/map/index.html)

[`docs/map/index.html`](docs/map/index.html) is a 3D map of every mapped sale.
Each column's height shows its $/SF and its colour shows the borough. Click a
column to see the deal: price, size, warehouse type, any flags, and the four
nearest comparable sales of a similar size. You can filter by year, borough
and size, show or hide land-driven sales, and press **Play** to watch the
market build up from 2023 to 2026. The figures at the top update to match the
filters.

The card above shows why comps matter. 155 King Street in Red Hook sold for
$958/SF as part of the January 2026 self-storage portfolio, while warehouses
within about a mile traded at $245–333/SF.

To open it locally, run `python -m http.server` in `docs/map/` and visit
`http://localhost:8000`. Opening the file directly won't work, because the
page loads its data files over HTTP.

## Charts

![Median warehouse price per square foot by borough](docs/charts/price_trend.png)

![The most active warehouse submarkets](docs/charts/top_submarkets.png)

![Median price per square foot by building size](docs/charts/size_premium.png)

## Results

Median $/SF, excluding land-driven sales (see methodology):

| Borough | 2023 | 2024 | 2025 | 2026 (Jan–Oct) |
|---|---|---|---|---|
| Bronx | $335 | $409 | $304 | $310 |
| Brooklyn | $484 | $371 | $549 | $588 |
| Queens | $452 | $488 | $509 | $479 |

Number of sales:

| Borough | 2023 | 2024 | 2025 | 2026 (Jan–Oct) |
|---|---|---|---|---|
| Bronx | 20 | 19 | 21 | 21 |
| Brooklyn | 61 | 65 | 48 | 58 |
| Queens | 43 | 41 | 38 | 57 |
| **Total** | **124** | **125** | **107** | **136** |

Full tables are in [`output/`](output/):

| File | What it shows |
|---|---|
| `warehouse_sales.csv` | Every sale, with $/SF and all flags |
| `summary_by_borough_year.csv` | Borough × year |
| `summary_by_neighborhood_year.csv` | Neighborhood × year |
| `summary_by_neighborhood.csv` | Neighborhoods over the whole period, most active first |
| `summary_by_type.csv` | Borough × warehouse type (E1, E2, E7, E9) |
| `summary_by_size.csv` | Borough × building size band |
| `summary_wide.csv` | Neighborhood × year, one column per year |

## Methodology: what counts as a comparable sale

Raw DOF records can't be used as-is. These are the judgement calls behind the
numbers, each one coded, logged and tested:

| Issue in the raw data | How it's handled | Effect |
|---|---|---|
| Nominal transfers ($0, $10, related-party deeds) | Sales under $500,000 removed | 294 of 830 warehouse records dropped |
| The same sale listed in two DOF files | Matched on block, lot, address, date and price | 9,649 duplicate rows removed (all from the Nov–Dec 2025 overlap between the 2025 and rolling files) |
| **Portfolio deals**: DOF puts the full deal price on every lot | Lots on the same block, same date and same price merged into one sale, with their square footage added up | 65 lots → 31 deals. A $28M three-lot Jamaica deal went from a misleading $5,333/SF to $1,023/SF |
| **Unit sales in shared complexes**: each unit listed with the whole complex's SF | Sales with a unit number in the address removed | 10 Hunts Point Food Distribution Center units, which had shown $0.18 – $4.59/SF |
| **Land-driven sales**: a small building on a large lot (industrial outdoor storage, truck yards, development sites) | Flagged when building SF is under 25% of lot SF; kept in the data but left out of the headline medians | 23 sales flagged, e.g. an 845 SF building on a Crown Heights site that sold for $45M ($53,254/SF of building) |
| Outliers in general | **Median** $/SF reported, not the average | One bad record barely moves a median |

`median_price_per_gsf_all` in each summary keeps the land-driven sales in,
so you can see how much the flag matters. It moves most medians by under 5%.

## Limitations

- **2026 is a partial year** (January – October). DOF also adds late
  recordings as it republishes, so recent months may still pick up sales.
- **Portfolios across blocks** (like the January 2026 self-storage deal) are
  not merged automatically. Their prices are allocated per property, so each
  is still a valid per-building data point, but they inflate counts and volume.
- **Small samples.** Many neighborhood-year cells contain 1 to 3 sales.
  Read each median next to its `sale_count`.
- **Gross SF comes from DOF records,** which can be outdated or wrong,
  especially for older buildings.
- **Building class at time of sale** decides what counts as a warehouse. A
  warehouse bought for conversion is included; a building converted to
  warehouse use after the sale is not.

---

## Running it yourself

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m warehouse_sales.main
```

The script downloads the DOF files into `data/raw/`, runs the pipeline,
writes the CSVs to `output/` and the charts to `docs/charts/`, and prints a
borough-by-year summary.

| Option | What it does |
|---|---|
| `--skip-download` | Use only files already in `data/raw/` (`.xlsx`, `.xls` or `.pdf`) |
| `--refresh` | Download the files again even if they're already saved |
| `--window calendar` | Whole calendar years: 2023 – 2025 plus 2026 to date (default) |
| `--window trailing` | Exactly 36 months back from the newest sale |
| `--end-date YYYY-MM-DD` | End the window on a chosen date |
| `--raw-dir`, `--out-dir` | Change the input and output folders |

If a DOF link has moved, download the files from the
[Rolling Sales](https://www.nyc.gov/site/finance/property/property-rolling-sales-data.page)
and [Annualized Sales](https://www.nyc.gov/site/finance/property/property-annualized-sales-update.page)
pages, save them in `data/raw/` with names like `rolling_queens.xlsx` and
`annual_2025_queens.xlsx`, and run with `--skip-download`.

## How the pipeline works

```
download ─► load ─► clean & filter ─► summarize ─► CSVs + charts
```

**Step 0: Settings (`config.py`).** Every adjustable rule lives here: the
boroughs, the `E` class prefix, the $500k minimum, the date window, the
land-driven threshold and the size bands.

**Step 1: Download (`download.py`).** DOF publishes a *rolling* file (latest
12 months) and an *annualized* file for each finished year, one per borough.
The script downloads the rolling file plus the recent annual files, caches
them in `data/raw/`, and carries on with a warning if a file is missing.

**Step 2: Load (`load.py`, `pdf_reader.py`).**
- **Excel:** DOF puts title rows above the real headers, and how many varies
  by year. The loader finds the header row by looking for "SALE PRICE",
  cleans up the header text, keeps the needed columns, and records which file
  each row came from.
- **PDF:** a PDF has no cells, only characters at positions on the page.
  Excel centers each header in its cell, so a cell's right edge is as far
  from the header's center as its left edge. Working left to right across
  each page, the reader rebuilds the column boundaries this way, nudging each
  one into the nearest empty vertical strip, then places every character in
  its column. On the 2025 – 2026 rolling files, its row counts matched an
  independent `pdftotext` count exactly: 26,507 for Queens, 23,044 for
  Brooklyn and 6,507 for the Bronx.

**Step 3: Clean and filter (`transform.py`).** Each step logs how many rows
it kept (see `output/run_log.txt`):

| Step | What it does |
|---|---|
| 3a. Types | Text to numbers and dates. Excel and PDF write dates differently (`2025-01-01 00:00:00` vs `01/01/2025`), so dates are parsed with `format="mixed"`; otherwise pandas silently blanks one format |
| 3b. Duplicates | Removes sales listed in two files (block + lot + address + date + price; the address separates co-op units that share a lot) |
| 3c. Window | Calendar years 2023 – 2026 by default, ending at the newest sale DOF has published |
| 3d. Warehouses | Building class at time of sale starts with `E` |
| 3e. Price floor | $500,000 or more |
| 3f. Unit sales | Drops units inside shared complexes |
| 3g. Portfolios | Merges multi-lot deals; each lot's SF counted once |
| 3h. Metrics | `price_per_gsf`, `gsf_to_land_ratio`, `land_driven`, `size_band`, `warehouse_type` |
| 3i. Locations | Latitude and longitude for the map (see below) |

**Step 3i: Locations (`geocode.py`).** DOF's files have no coordinates. NYC
Open Data publishes the same sales with latitude and longitude per lot
("NYC Citywide Annualized Calendar Sales Update"). Save that CSV as
`data/raw/nyc_sales_coordinates.csv`. A lot doesn't move, so a sale of the
same lot in any year gives its location. 401 sales match their exact lot. For
89 more, mostly 2026 sales on lots that hadn't sold in the previous ten
years, the sale is placed at the centre of its block, averaged from the
block's other lots (typically within about 100 m). 2 sales can't be placed
and are left off the map. Each sale's `location_precision` says which method
was used. Borough outlines come from NYC Department of City Planning,
simplified with `tools/simplify_boroughs.py`.

**Step 4: Summarize (`summarize.py`).** Groups by borough, neighborhood,
year, type and size. Reports the sale count, the land-driven count, the
headline median $/SF (excluding land-driven sales), the all-sales median
and the median deal size.

**Step 5: Output (`main.py`, `charts.py`).** Writes the CSVs, draws the
charts and exports `docs/map/sales.json` for the map. Borough colors are the same in every chart, every series is also
labeled with text, and the palette was checked for color-blind readers.

## Tests

```bash
python -m pytest
```

10 tests use small fake DOF files and data frames to check each rule: title
rows above the headers, duplicates, cheap sales, non-warehouse classes,
zero-SF records, the date windows, mixed date formats, unit sales,
portfolio merging (including SF counted once per lot), the land-driven
exclusion and the lot-then-block location lookup.
