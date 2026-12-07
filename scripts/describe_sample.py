"""Summary table, country shares, and price-vs-slopes plot for a prepared resort sample."""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def summarize(sample: pd.DataFrame) -> pd.DataFrame:
    # shortcut: assumes sample is already filtered by #2 (positive Price/slopes, valid elevations)
    df = sample.assign(
        **{"Vertical drop": sample["Highest point"] - sample["Lowest point"]}
    )
    rows = []
    for col, unit in [("Price", "EUR"), ("Total slopes", "km"), ("Vertical drop", "m")]:
        s = df[col]
        q25, med, q75 = s.quantile([0.25, 0.50, 0.75])
        rows.append(
            {
                "variable": col,
                "unit": unit,
                "n": int(s.count()),
                "mean": float(s.mean()),
                "std": float(s.std()),
                "min": float(s.min()),
                "p25": float(q25),
                "median": float(med),
                "p75": float(q75),
                "max": float(s.max()),
            }
        )
    return pd.DataFrame(rows)


def summarize_countries(sample: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
    counts = sample["Country"].value_counts()
    total = len(sample)
    rows = [
        {"country": c, "resorts": int(n), "share_pct": 100.0 * n / total}
        for c, n in counts.head(top_n).items()
    ]
    rest = counts.iloc[top_n:]
    if not rest.empty:
        n_rest = int(rest.sum())
        rows.append(
            {
                "country": f"Other ({len(rest)} countries)",
                "resorts": n_rest,
                "share_pct": 100.0 * n_rest / total,
            }
        )
    return pd.DataFrame(rows)


def plot_price_vs_slopes(sample: pd.DataFrame, output_path: Path) -> plt.Figure:
    us = sample[sample["Country"] == "United States"]
    other = sample[sample["Country"] != "United States"]

    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=200)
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
    if not us.empty:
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
        f"Sample: {len(sample)} resorts, {sample['Country'].nunique()} countries",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=9.5,
        color="#555555",
    )
    ax.grid(True, linestyle="--", alpha=0.35, color="#999999")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()

    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=200, bbox_inches="tight")
    plt.close(fig)
    return fig


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Prepared resort sample CSV")
    parser.add_argument(
        "--table-out", type=Path, help="Save summary table CSV (default: stdout)"
    )
    parser.add_argument(
        "--countries-out", type=Path, help="Save country shares CSV (optional)"
    )
    parser.add_argument(
        "--plot-out", type=Path, help="Save price-vs-slopes PNG (optional)"
    )
    args = parser.parse_args()

    sample = pd.read_csv(args.sample)
    summary = summarize(sample)
    if args.table_out:
        args.table_out.parent.mkdir(parents=True, exist_ok=True)
        summary.to_csv(args.table_out, index=False)
    else:
        summary.to_csv(sys.stdout, index=False)

    if args.countries_out:
        args.countries_out.parent.mkdir(parents=True, exist_ok=True)
        summarize_countries(sample).to_csv(args.countries_out, index=False)

    if args.plot_out:
        plot_price_vs_slopes(sample, args.plot_out)


if __name__ == "__main__":
    main()
