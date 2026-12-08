"""Estimate both OLS models on a single prepared resort sample."""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

NUMERIC = ["Price", "Total slopes", "Highest point", "Lowest point"]
REQUIRED = ["ID", "Country", *NUMERIC]
TERM = "log_slopes"
MODELS = {
    "simple": "log_price ~ log_slopes",
    "main": "log_price ~ log_slopes + vertical_100m + C(Country)",
}


def estimate(sample):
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
    if sample["Country"].isna().any() or sample["Country"].str.strip().eq("").any():
        raise ValueError("Country must be present for every resort")
    if sample["Country"].nunique() < 2:
        raise ValueError("Expected at least two countries for the main model")

    numeric = sample[NUMERIC].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError(
            "Expected finite values for price, slope length and elevations"
        )
    if (numeric[["Price", "Total slopes"]] <= 0).any().any():
        raise ValueError("Price and Total slopes must be positive")
    vertical = (numeric["Highest point"] - numeric["Lowest point"]) / 100
    if not np.isfinite(vertical).all() or (vertical < 0).any():
        raise ValueError("Expected a finite, nonnegative vertical drop")

    data = pd.DataFrame(
        {
            "log_price": np.log(numeric["Price"]),
            TERM: np.log(numeric["Total slopes"]),
            "vertical_100m": vertical,
            "Country": sample["Country"],
        }
    )
    if data["log_price"].nunique() < 2:
        raise ValueError("R² requires variation in log price")

    rows = []
    for name, formula in MODELS.items():
        model = smf.ols(formula, data=data, missing="raise")
        n_rows, n_terms = model.exog.shape
        if n_rows <= n_terms or np.linalg.matrix_rank(model.exog) < n_terms:
            raise ValueError(
                f"{name}: model needs full rank and residual degrees of freedom"
            )
        ols = model.fit()
        if np.any(
            np.isclose(ols.get_influence().hat_matrix_diag, 1, rtol=0, atol=1e-12)
        ):
            raise ValueError(
                f"{name}: HC3 requires leverage below one for every resort"
            )

        fit = ols.get_robustcov_results(cov_type="HC3", use_t=False)
        term_index = model.exog_names.index(TERM)
        beta = fit.params[term_index]
        ci_low, ci_high = fit.conf_int(alpha=0.05)[term_index]
        p_value = fit.pvalues[term_index]
        if not np.isfinite([beta, ci_low, ci_high, p_value, fit.rsquared]).all():
            raise ValueError(f"{name}: nonfinite OLS results or HC3 inference")

        rows.append(
            {
                "model": name,
                "n": int(fit.nobs),
                "countries": data["Country"].nunique(),
                "r_squared": fit.rsquared,
                "beta_log_slopes": beta,
                "ci_95_low": ci_low,
                "ci_95_high": ci_high,
                "p_value": p_value,
                "p_value_beta_gt_zero": p_value / 2 if beta >= 0 else 1 - p_value / 2,
                "se_type": fit.cov_type,
                "effect_10pct": 100 * (1.1**beta - 1),
            }
        )

    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sample", type=Path, help="Prepared resort sample (UTF-8 CSV)")
    args = parser.parse_args()
    try:
        sample = pd.read_csv(args.sample, dtype={"ID": "string", "Country": "string"})
        table = estimate(sample)
    except (OSError, ValueError) as error:
        parser.exit(2, f"estimate_ols: {error}\n")
    table.to_csv(sys.stdout, index=False)


if __name__ == "__main__":
    main()
