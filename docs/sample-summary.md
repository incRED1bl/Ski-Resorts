# Sample Summary and Price vs. Slope Length Plot

The script [`scripts/describe_sample.py`](../scripts/describe_sample.py) takes the prepared sample CSV from [issue #2](https://github.com/incRED1bl/Ski-Resorts/issues/2) (UTF-8 CSV with the same required columns as issue #5: `ID`, `Country`, `Price`, `Total slopes`, `Highest point`, `Lowest point`).

## How to Run

From the repository root, where `sample.csv` is the agreed sample from #2:

```bash
uv sync --locked
uv run python scripts/describe_sample.py sample.csv \
  --table-out sample-summary.csv \
  --countries-out sample-countries.csv \
  --plot-out figures/price_vs_slopes.png
```

## Summary Table

The statistics below are computed on the preliminary sample built from `data/raw/resorts.csv` using the filtering rules in [`data/README.md`](../data/README.md) (`Price > 0`, `Total slopes > 0`, `Highest point >= Lowest point`, countries with at least 2 resorts: **N = 478 resorts, 25 countries**). Once #2 is merged, the same command regenerates the table and chart on the final CSV.

| Variable | Unit | N | Mean | SD | Min | Q25 | Median | Q75 | Max |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Adult day ski-pass price (`Price`) | € | 478 | 50.07 | 20.84 | 17.0 | 37.0 | 46.0 | 55.0 | 141.0 |
| Total slope length (`Total slopes`) | km | 478 | 87.86 | 102.50 | 2.0 | 32.0 | 55.0 | 100.0 | 600.0 |
| Vertical drop (`Highest - Lowest`) | m | 478 | 963.92 | 486.58 | 4.0 | 612.8 | 920.0 | 1248.8 | 2509.0 |

### Sample Composition by Country

Five countries account for nearly three-quarters of the sample (72.8%):

| Country | Resorts | Share, % |
| --- | ---: | ---: |
| Austria | 89 | 18.6 |
| France | 80 | 16.7 |
| United States | 77 | 16.1 |
| Switzerland | 59 | 12.3 |
| Italy | 43 | 9.0 |
| Other (20 countries) | 130 | 27.2 |
| **Total (25 countries)** | **478** | **100.0** |

## Chart for Slides

![Ski-Pass Price vs. Total Slope Length](../figures/price_vs_slopes.png)

## Key Observation for Slides

> Total slope length is strongly right-skewed (median 55 km vs. max 600 km), and US resorts (up to €141 at 100–250 km of slopes) sit systematically above European resorts — including mega-resorts with 400–600 km of slopes (€48–66) — which motivates taking logarithms and controlling for country fixed effects in our main model.
