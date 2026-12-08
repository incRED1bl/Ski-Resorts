"""Compare the main OLS estimate after excluding a country or influential resorts."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

FORMULA = "log_price ~ log_slopes + vertical_100m + C(Country)"
TERM = "log_slopes"
TOP_RESORTS = 5


def fit_main(sample: pd.DataFrame):
    model = smf.ols(FORMULA, data=sample, missing="raise")
    n, p = model.exog.shape
    if n <= p or np.linalg.matrix_rank(model.exog) != p:
        raise ValueError(
            "The main model needs full rank and residual degrees of freedom"
        )
    fit = model.fit()
    leverage = fit.get_influence().hat_matrix_diag
    if np.any(np.isclose(leverage, 1, atol=1e-12, rtol=0)):
        raise ValueError("HC3 requires leverage below one for every resort")
    return fit, leverage


def summarize(scenario, sample, fit, excluded="", singleton_ids=""):
    robust = fit.get_robustcov_results(cov_type="HC3", use_t=False)
    idx = fit.model.exog_names.index(TERM)
    beta = float(robust.params[idx])
    low, high = robust.conf_int(alpha=0.05)[idx]
    if not np.isfinite([beta, low, high]).all():
        raise ValueError(f"{scenario}: nonfinite OLS estimate or HC3 interval")
    return {
        "scenario": scenario,
        "excluded": excluded,
        "additional_singleton_resort_ids": singleton_ids,
        "n": int(robust.nobs),
        "countries": sample["Country"].nunique(),
        "beta_log_slopes": beta,
        "ci_95_low": low,
        "ci_95_high": high,
    }


def sensitivity(sample: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    id_cols = ["ID", "Resort", "Country"]
    numeric = ["Price", "Total slopes", "Highest point", "Lowest point"]
    missing = set(id_cols + numeric) - set(sample.columns)
    if missing:
        raise ValueError(f"Missing columns: {', '.join(sorted(missing))}")
    sample = sample.reset_index(drop=True).copy()
    for column in ("ID", "Country"):
        sample[column] = sample[column].astype("string").str.strip()
        if sample[column].isna().any() or sample[column].eq("").any():
            raise ValueError(f"{column} must be present for every resort")
    if not sample["ID"].is_unique:
        raise ValueError("Expected one row per resort ID")

    country_sizes = sample.groupby("Country").size()
    if len(country_sizes) < 2 or country_sizes.min() < 2:
        raise ValueError(
            "Expected at least two countries with two or more resorts each"
        )
    sample[numeric] = sample[numeric].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(sample[numeric].to_numpy(dtype=float, na_value=np.nan)).all():
        raise ValueError("Price, slope length and elevations must be finite")
    vertical = (sample["Highest point"] - sample["Lowest point"]) / 100
    if (
        (sample[["Price", "Total slopes"]] <= 0).any().any()
        or (vertical < 0).any()
        or not np.isfinite(vertical).all()
    ):
        raise ValueError(
            "Expected positive price and slope length and valid elevations"
        )
    sample = sample.assign(
        log_price=np.log(sample["Price"]),
        log_slopes=np.log(sample["Total slopes"]),
        vertical_100m=vertical,
    )

    baseline, leverage = fit_main(sample)
    idx = baseline.model.exog_names.index(TERM)
    # OLS case-deletion identity for beta(without i) minus beta(full).
    delta = -baseline.model.pinv_wexog[idx] * baseline.resid / (1 - leverage)
    influential = (
        sample[id_cols]
        .assign(delta_beta=delta, abs_delta_beta=abs(delta))
        .sort_values(["abs_delta_beta", "ID"], ascending=[False, True])
        .head(TOP_RESORTS)
        .assign(beta_without_resort=baseline.params[TERM] + delta)
        .drop(columns="abs_delta_beta")
    )

    largest_country = country_sizes.sort_index().idxmax()
    without_country = sample.loc[sample["Country"] != largest_country]
    country_fit, _ = fit_main(without_country)
    without_influential = sample.drop(index=influential.index)
    remaining_sizes = without_influential.groupby("Country")["ID"].transform("size")
    singletons = without_influential.loc[remaining_sizes == 1, "ID"]
    without_influential = without_influential.loc[remaining_sizes >= 2]
    influential_fit, _ = fit_main(without_influential)

    rows = [
        summarize("baseline", sample, baseline),
        summarize(
            "without_largest_country", without_country, country_fit, largest_country
        ),
        summarize(
            "without_top_5_influential_resorts",
            without_influential,
            influential_fit,
            ", ".join(influential["ID"]),
            ", ".join(singletons),
        ),
    ]
    return pd.DataFrame(rows), influential.reset_index(drop=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Prepared resort sample (UTF-8 CSV)")
    parser.add_argument(
        "--influence-out", type=Path, help="Save the top five resorts to CSV"
    )
    args = parser.parse_args()
    if args.influence_out and args.influence_out.resolve() == args.sample.resolve():
        parser.error("The sample and influence table must use distinct paths")

    try:
        sample = pd.read_csv(args.sample, dtype={"ID": "string", "Country": "string"})
        table, influential = sensitivity(sample)
        if args.influence_out:
            args.influence_out.parent.mkdir(parents=True, exist_ok=True)
            influential.to_csv(args.influence_out, index=False)
        table.to_csv(sys.stdout, index=False)
    except (OSError, ValueError) as error:
        parser.exit(2, f"check_sensitivity: {error}\n")


if __name__ == "__main__":
    main()
