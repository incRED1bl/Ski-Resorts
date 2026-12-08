"""Build the common resort sample and record the count after each filter."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

NUMERIC = ["Price", "Total slopes", "Highest point", "Lowest point"]
COLUMNS = ["ID", "Resort", "Country", *NUMERIC]


def prepare_sample(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    missing = set(COLUMNS) - set(raw.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")

    sample = raw[COLUMNS].copy()
    for column in ("ID", "Resort", "Country"):
        sample[column] = sample[column].astype("string").str.strip().replace("", pd.NA)
    if sample["ID"].isna().any() or not sample["ID"].is_unique:
        raise ValueError("Resolve blank or duplicate resort IDs in the source first")
    named = sample.dropna(subset=["Country", "Resort"])
    if named.duplicated(["Country", "Resort"]).any():
        raise ValueError("Resolve repeated country/resort pairs in the source first")

    sample[NUMERIC] = sample[NUMERIC].apply(pd.to_numeric, errors="coerce")
    audit = []

    def record(step: str, retained: pd.DataFrame) -> None:
        n = len(retained)
        audit.append(
            {
                "step": step,
                "excluded": (audit[-1]["resorts"] - n) if audit else 0,
                "resorts": n,
                "countries": retained["Country"].nunique(),
            }
        )

    record("raw", sample)
    finite = np.isfinite(sample[NUMERIC].to_numpy(dtype=float, na_value=np.nan)).all(
        axis=1
    )
    sample = sample.loc[sample["Country"].notna() & finite]
    record("country_and_finite_values", sample)
    sample = sample.loc[sample["Price"] > 0]
    record("positive_price", sample)
    sample = sample.loc[sample["Total slopes"] > 0]
    record("positive_slope_length", sample)
    sample = sample.loc[sample["Highest point"] >= sample["Lowest point"]]
    record("valid_elevation_order", sample)
    country_sizes = sample.groupby("Country")["ID"].transform("size")
    sample = sample.loc[country_sizes >= 2]
    record("at_least_two_resorts_per_country", sample)

    return sample.reset_index(drop=True), pd.DataFrame(audit)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Raw Windows-1252 resorts CSV")
    parser.add_argument("sample", type=Path, help="Output path for the UTF-8 sample")
    parser.add_argument("--audit-out", type=Path, help="Save filter counts to this CSV")
    args = parser.parse_args()
    if args.sample.resolve() == args.source.resolve() or (
        args.audit_out
        and args.audit_out.resolve() in {args.sample.resolve(), args.source.resolve()}
    ):
        parser.error("The source, sample and audit must use distinct paths")

    try:
        raw = pd.read_csv(args.source, encoding="cp1252", dtype="string")
        sample, audit = prepare_sample(raw)
        if sample.empty:
            raise ValueError("No resorts remain after filtering")
        args.sample.parent.mkdir(parents=True, exist_ok=True)
        sample.to_csv(args.sample, index=False)
        if args.audit_out:
            args.audit_out.parent.mkdir(parents=True, exist_ok=True)
            audit.to_csv(args.audit_out, index=False)
        else:
            audit.to_csv(sys.stdout, index=False)
    except (OSError, ValueError) as error:
        parser.exit(2, f"prepare_sample: {error}\n")


if __name__ == "__main__":
    main()
