"""Build descriptive summary tables and a price-vs-slopes plot for a prepared sample."""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NUMERIC = ["Price", "Total slopes", "Highest point", "Lowest point"]
REQUIRED = ["ID", "Country", *NUMERIC]


def validate_sample(sample: pd.DataFrame) -> pd.DataFrame:
    """Validate prepared sample invariants and return numeric columns with vertical drop."""
    missing = set(REQUIRED) - set(sample.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")

    ids = sample["ID"].astype("string")
    if (
        sample.empty
        or ids.isna().any()
        or ids.str.strip().eq("").any()
        or not ids.is_unique
    ):
        raise ValueError("Expected a nonempty sample with one row per nonmissing ID")

    countries = sample["Country"].astype("string")
    if countries.isna().any() or countries.str.strip().eq("").any():
        raise ValueError("Country must be present for every resort")

    numeric = sample[NUMERIC].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError(
            "Expected finite values for price, slope length and elevations"
        )
    if (numeric[["Price", "Total slopes"]] <= 0).any().any():
        raise ValueError("Price and Total slopes must be positive")

    vertical_drop = numeric["Highest point"] - numeric["Lowest point"]
    if not np.isfinite(vertical_drop).all() or (vertical_drop < 0).any():
        raise ValueError("Expected a finite, nonnegative vertical drop")

    prepared = pd.DataFrame(
        {
            "ID": ids,
            "Country": countries,
            "Price": numeric["Price"].astype(float),
            "Total slopes": numeric["Total slopes"].astype(float),
            "Vertical drop": vertical_drop.astype(float),
        }
    )
    return prepared


def summarize(sample: pd.DataFrame) -> pd.DataFrame:
    """Compute summary statistics for price (EUR), total slopes (km), and vertical drop (m)."""
    prepared = validate_sample(sample)
    specs = [
        ("Price", "EUR"),
        ("Total slopes", "km"),
        ("Vertical drop", "m"),
    ]
    rows = []
    for column, unit in specs:
        series = prepared[column]
        q25, median, q75 = series.quantile([0.25, 0.50, 0.75])
        rows.append(
            {
                "variable": column,
                "unit": unit,
                "n": int(series.count()),
                "mean": float(series.mean()),
                "std": float(series.std(ddof=1)),
                "min": float(series.min()),
                "p25": float(q25),
                "median": float(median),
                "p75": float(q75),
                "max": float(series.max()),
            }
        )
    return pd.DataFrame(rows)


def summarize_countries(sample: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
    """Compute resort counts and shares by country (top_n plus aggregated remainder)."""
    prepared = validate_sample(sample)
    counts = prepared["Country"].value_counts()
    total = len(prepared)

    top = counts.head(top_n)
    rows = [
        {
            "country": country,
            "resorts": int(count),
            "share_pct": 100.0 * count / total,
        }
        for country, count in top.items()
    ]
    remainder = counts.iloc[top_n:]
    if not remainder.empty:
        rest_resorts = int(remainder.sum())
        rows.append(
            {
                "country": f"Other ({len(remainder)} countries)",
                "resorts": rest_resorts,
                "share_pct": 100.0 * rest_resorts / total,
            }
        )
    return pd.DataFrame(rows)


def plot_price_vs_slopes(sample: pd.DataFrame, output_path: Path) -> plt.Figure:
    """Plot adult day ski-pass price (EUR) against total slope length (km)."""
    prepared = validate_sample(sample)
    n_resorts = len(prepared)
    n_countries = prepared["Country"].nunique()

    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=200)

    has_us = (prepared["Country"] == "United States").any()
    if has_us:
        us_mask = prepared["Country"] == "United States"
        other = prepared.loc[~us_mask]
        us = prepared.loc[us_mask]
        ax.scatter(
            other["Total slopes"],
            other["Price"],
            alpha=0.65,
            s=36,
            color="#2B5B84",
            edgecolors="white",
            linewidths=0.4,
            label=f"Other countries (n = {len(other)})",
        )
        ax.scatter(
            us["Total slopes"],
            us["Price"],
            alpha=0.8,
            s=42,
            color="#D95F02",
            edgecolors="white",
            linewidths=0.4,
            label=f"United States (n = {len(us)})",
        )
        ax.legend(
            frameon=True, facecolor="white", edgecolor="#DDDDDD", loc="upper right"
        )
    else:
        ax.scatter(
            prepared["Total slopes"],
            prepared["Price"],
            alpha=0.7,
            s=38,
            color="#2B5B84",
            edgecolors="white",
            linewidths=0.4,
        )

    ax.set_xlabel("Total slopes (km)", fontsize=11)
    ax.set_ylabel("Adult day ski-pass price (€)", fontsize=11)
    ax.set_title(
        "Ski-Pass Price vs. Total Slope Length",
        fontsize=13,
        fontweight="bold",
        pad=18,
    )
    ax.text(
        0.5,
        1.015,
        f"Sample: {n_resorts} resorts, {n_countries} countries",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=9.5,
        color="#555555",
    )

    ax.grid(True, linestyle="--", alpha=0.35, color="#999999")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Prepared resort sample (UTF-8 CSV)")
    parser.add_argument(
        "--table-out",
        type=Path,
        default=None,
        help="Optional path to save the summary statistics CSV (defaults to stdout)",
    )
    parser.add_argument(
        "--countries-out",
        type=Path,
        default=None,
        help="Optional path to save the country composition CSV",
    )
    parser.add_argument(
        "--plot-out",
        type=Path,
        default=None,
        help="Optional path to save the price-vs-slopes scatter plot PNG",
    )
    args = parser.parse_args()

    try:
        sample = pd.read_csv(args.sample, dtype={"ID": "string", "Country": "string"})
        summary = summarize(sample)
        countries = summarize_countries(sample)
        if args.plot_out is not None:
            plot_price_vs_slopes(sample, args.plot_out)
    except (OSError, ValueError) as error:
        parser.exit(2, f"describe_sample: {error}\n")

    if args.table_out is not None:
        args.table_out.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(args.table_out, index=False)
    else:
        summary.to_csv(sys.stdout, index=False)

    if args.countries_out is not None:
        args.countries_out.parent.mkdir(parents=True, exist_ok=True)
        countries.to_csv(args.countries_out, index=False)


if __name__ == "__main__":
    main()
