# Sample Summary and Price vs. Slope Length Plot

The script [`scripts/describe_sample.py`](../scripts/describe_sample.py) takes the prepared sample CSV from [issue #2](https://github.com/incRED1bl/Ski-Resorts/issues/2) (UTF-8 CSV with the same required columns as issue #5: `ID`, `Country`, `Price`, `Total slopes`, `Highest point`, `Lowest point`).

## How to Run

From the repository root, using the common sample at `data/processed/resorts.csv` from [PR #16](https://github.com/incRED1bl/Ski-Resorts/pull/16). This command requires that PR's CSV; it is not included in this branch before #16 is merged.

```bash
uv sync --locked
uv run python scripts/describe_sample.py data/processed/resorts.csv \
  --table-out sample-summary.csv \
  --countries-out sample-countries.csv \
  --plot-out figures/price_vs_slopes.png
```

## Summary Table

The statistics below were checked against the common CSV in [PR #16 at `ac7e995`](https://github.com/incRED1bl/Ski-Resorts/tree/ac7e995c5b2d7a4507f771384b22f0f859aa1e14): **N = 478 resorts, 25 countries**. Its SHA-256 is `b78622e9dc95fbb9e585600ec104d1a1da6fd5947bbdced8f4e82a446d669822`. The summary tables agree with the values below and the regenerated chart matches the committed PNG byte for byte. The sample keeps positive prices and slope lengths, valid elevation order, complete model fields, and at least two resorts per country after filtering. Once #16 is merged, the command above uses the CSV directly from the repository.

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

> Total slope length is strongly right-skewed (median 55 km vs. max 600 km). Among resorts with 100–250 km of slopes, the median ski-pass price is €99 in the United States (29 resorts) and €49 in Europe (66 resorts). This descriptive comparison motivates taking logarithms and controlling for country fixed effects in our main model.

The 100–250 km interval includes both endpoints. Europe is identified by joining `Continent` from the raw CSV to the common sample on `ID`; it is not defined as all non-US resorts. These medians do not control for vertical drop or other resort characteristics.

For the slide assembly in [#9](https://github.com/incRED1bl/Ski-Resorts/issues/9), use the chart above and the quoted observation together. The chart and summary tables use all 478 resorts; only the median comparison uses the 100–250 km subset.
