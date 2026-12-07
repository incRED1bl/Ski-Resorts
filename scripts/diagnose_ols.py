"""Diagnose OLS assumptions, run heteroskedasticity tests, and compare classical vs HC3 SE."""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.diagnostic import het_breuschpagan

NUMERIC = ["Price", "Total slopes", "Highest point", "Lowest point"]
REQUIRED = ["ID", "Country", *NUMERIC]
TERM = "log_slopes"
MAIN_FORMULA = "log_price ~ log_slopes + vertical_100m + C(Country)"


def prepare_model_data(sample: pd.DataFrame) -> pd.DataFrame:
    """Validate prepared sample invariants and build regression variables for the main model."""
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
    if countries.nunique() < 2:
        raise ValueError("Expected at least two countries for the main model")

    numeric = sample[NUMERIC].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError(
            "Expected finite values for price, slope length and elevations"
        )
    if (numeric[["Price", "Total slopes"]] <= 0).any().any():
        raise ValueError("Price and Total slopes must be positive")

    vertical = (numeric["Highest point"] - numeric["Lowest point"]) / 100.0
    if not np.isfinite(vertical).all() or (vertical < 0).any():
        raise ValueError("Expected a finite, nonnegative vertical drop")

    data = pd.DataFrame(
        {
            "log_price": np.log(numeric["Price"].astype(float)),
            TERM: np.log(numeric["Total slopes"].astype(float)),
            "vertical_100m": vertical.astype(float),
            "Country": countries,
        }
    )
    if data["log_price"].nunique() < 2:
        raise ValueError("Model diagnostics require variation in log price")
    return data


def fit_main_model(sample: pd.DataFrame):
    """Fit the main OLS model from #5 and verify full rank and leverage < 1 for HC3."""
    data = prepare_model_data(sample)
    model = smf.ols(MAIN_FORMULA, data=data, missing="raise")
    n_rows, n_terms = model.exog.shape
    if n_rows <= n_terms or np.linalg.matrix_rank(model.exog) < n_terms:
        raise ValueError("main: model needs full rank and residual degrees of freedom")

    ols = model.fit()
    if np.any(np.isclose(ols.get_influence().hat_matrix_diag, 1, rtol=0, atol=1e-12)):
        raise ValueError("main: HC3 requires leverage below one for every resort")
    return ols, data


def compare_standard_errors(sample: pd.DataFrame) -> pd.DataFrame:
    """Compare classical (homoskedastic) and HC3 standard errors and 95% CIs for log_slopes."""
    ols, data = fit_main_model(sample)
    hc3 = ols.get_robustcov_results(cov_type="HC3", use_t=False)
    term_index = ols.model.exog_names.index(TERM)
    n_countries = int(data["Country"].nunique())

    rows = []
    for label, fit in [("classical", ols), ("HC3", hc3)]:
        params = np.asarray(fit.params, dtype=float)
        bse = np.asarray(fit.bse, dtype=float)
        conf_int = np.asarray(fit.conf_int(alpha=0.05), dtype=float)
        pvalues = np.asarray(fit.pvalues, dtype=float)

        beta = float(params[term_index])
        se = float(bse[term_index])
        ci_low = float(conf_int[term_index, 0])
        ci_high = float(conf_int[term_index, 1])
        p_value = float(pvalues[term_index])
        if not np.isfinite([beta, se, ci_low, ci_high, p_value]).all():
            raise ValueError(f"main ({label}): nonfinite inference results")

        rows.append(
            {
                "se_type": label,
                "n": int(fit.nobs),
                "countries": n_countries,
                "df_resid": int(fit.df_resid),
                "beta_log_slopes": beta,
                "se": se,
                "ci_95_low": ci_low,
                "ci_95_high": ci_high,
                "p_value": p_value,
                "p_value_beta_gt_zero": p_value / 2 if beta >= 0 else 1 - p_value / 2,
            }
        )
    return pd.DataFrame(rows)


def run_heteroskedasticity_tests(sample: pd.DataFrame) -> pd.DataFrame:
    """Run Breusch-Pagan (full exog) and Wooldridge special White (fitted, fitted^2) tests."""
    ols, _ = fit_main_model(sample)
    residuals = np.asarray(ols.resid, dtype=float)
    fitted = np.asarray(ols.fittedvalues, dtype=float)

    bp_lm, bp_lm_p, bp_f, bp_f_p = het_breuschpagan(residuals, ols.model.exog)
    bp_df = int(ols.model.exog.shape[1] - 1)

    fitted_exog = sm.add_constant(np.column_stack([fitted, fitted**2]))
    sw_lm, sw_lm_p, sw_f, sw_f_p = het_breuschpagan(residuals, fitted_exog)

    return pd.DataFrame(
        [
            {
                "test": "breusch_pagan",
                "lm_stat": float(bp_lm),
                "lm_df": bp_df,
                "lm_pvalue": float(bp_lm_p),
                "f_stat": float(bp_f),
                "f_pvalue": float(bp_f_p),
            },
            {
                "test": "white_special_fitted",
                "lm_stat": float(sw_lm),
                "lm_df": 2,
                "lm_pvalue": float(sw_lm_p),
                "f_stat": float(sw_f),
                "f_pvalue": float(sw_f_p),
            },
        ]
    )


def plot_residuals_vs_fitted(sample: pd.DataFrame, output_path: Path) -> plt.Figure:
    """Plot OLS residuals against fitted log-price values for the main model."""
    ols, data = fit_main_model(sample)
    fitted = np.asarray(ols.fittedvalues, dtype=float)
    residuals = np.asarray(ols.resid, dtype=float)
    n_resorts = int(ols.nobs)
    n_countries = int(data["Country"].nunique())

    bp_lm, bp_lm_p, _, _ = het_breuschpagan(residuals, ols.model.exog)
    p_text = "p < 0.001" if bp_lm_p < 0.001 else f"p = {bp_lm_p:.3f}"

    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=200)
    ax.scatter(
        fitted,
        residuals,
        alpha=0.65,
        s=36,
        color="#2B5B84",
        edgecolors="white",
        linewidths=0.4,
    )
    ax.axhline(
        0.0, color="#C44E52", linestyle="--", linewidth=1.3, label="Нулевой остаток"
    )

    ax.set_xlabel("Предсказанное значение ln(Price)", fontsize=11)
    ax.set_ylabel("Остатки МНК (ln цены)", fontsize=11)
    ax.set_title(
        "Остатки против предсказаний (основная модель)",
        fontsize=13,
        fontweight="bold",
        pad=18,
    )
    ax.text(
        0.5,
        1.015,
        f"N = {n_resorts} курортов, {n_countries} стран · Тест Бройша–Пагана: LM = {bp_lm:.1f} ({p_text})",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=9.5,
        color="#555555",
    )

    ax.legend(frameon=True, facecolor="white", edgecolor="#DDDDDD", loc="upper right")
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
        "--se-out",
        type=Path,
        default=None,
        help="Optional path to save classical vs HC3 SE comparison CSV (defaults to stdout)",
    )
    parser.add_argument(
        "--tests-out",
        type=Path,
        default=None,
        help="Optional path to save heteroskedasticity test results CSV",
    )
    parser.add_argument(
        "--plot-out",
        type=Path,
        default=None,
        help="Optional path to save the residuals-vs-fitted PNG plot",
    )
    args = parser.parse_args()

    try:
        sample = pd.read_csv(args.sample, dtype={"ID": "string", "Country": "string"})
        se_table = compare_standard_errors(sample)
        het_table = run_heteroskedasticity_tests(sample)
        if args.plot_out is not None:
            plot_residuals_vs_fitted(sample, args.plot_out)
    except (OSError, ValueError) as error:
        parser.exit(2, f"diagnose_ols: {error}\n")

    if args.se_out is not None:
        args.se_out.parent.mkdir(parents=True, exist_ok=True)
        se_table.to_csv(args.se_out, index=False)
    else:
        se_table.to_csv(sys.stdout, index=False)

    if args.tests_out is not None:
        args.tests_out.parent.mkdir(parents=True, exist_ok=True)
        het_table.to_csv(args.tests_out, index=False)


if __name__ == "__main__":
    main()
