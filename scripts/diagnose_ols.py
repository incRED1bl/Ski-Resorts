"""OLS diagnostics for the main model: residuals plot, heteroskedasticity tests, classical vs HC3 SE."""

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

FORMULA = "log_price ~ log_slopes + vertical_100m + C(Country)"


def fit_main(sample: pd.DataFrame):
    # shortcut: assumes sample is already filtered by #2 (positive Price/slopes, >=2 resorts/country)
    df = pd.DataFrame(
        {
            "log_price": np.log(sample["Price"]),
            "log_slopes": np.log(sample["Total slopes"]),
            "vertical_100m": (sample["Highest point"] - sample["Lowest point"]) / 100,
            "Country": sample["Country"],
        }
    )
    return smf.ols(FORMULA, data=df).fit()


def compare_se(ols, n_countries: int) -> pd.DataFrame:
    hc3 = ols.get_robustcov_results(cov_type="HC3", use_t=False)
    idx = ols.model.exog_names.index("log_slopes")
    rows = []
    for label, fit in [("classical", ols), ("HC3", hc3)]:
        beta = float(np.asarray(fit.params)[idx])
        se = float(np.asarray(fit.bse)[idx])
        ci_low, ci_high = np.asarray(fit.conf_int(alpha=0.05))[idx]
        p_val = float(np.asarray(fit.pvalues)[idx])
        rows.append(
            {
                "se_type": label,
                "n": int(fit.nobs),
                "countries": n_countries,
                "df_resid": int(fit.df_resid),
                "beta_log_slopes": beta,
                "se": se,
                "ci_95_low": float(ci_low),
                "ci_95_high": float(ci_high),
                "p_value": p_val,
                "p_value_beta_gt_zero": p_val / 2 if beta >= 0 else 1 - p_val / 2,
            }
        )
    return pd.DataFrame(rows)


def heteroskedasticity_tests(ols) -> pd.DataFrame:
    bp_lm, bp_p, bp_f, bp_fp = het_breuschpagan(ols.resid, ols.model.exog)
    fitted = np.asarray(ols.fittedvalues)
    sw_lm, sw_p, sw_f, sw_fp = het_breuschpagan(
        ols.resid, sm.add_constant(np.column_stack([fitted, fitted**2]))
    )
    return pd.DataFrame(
        [
            {
                "test": "breusch_pagan",
                "lm_stat": bp_lm,
                "lm_df": ols.model.exog.shape[1] - 1,
                "lm_pvalue": bp_p,
                "f_stat": bp_f,
                "f_pvalue": bp_fp,
            },
            {
                "test": "white_special_fitted",
                "lm_stat": sw_lm,
                "lm_df": 2,
                "lm_pvalue": sw_p,
                "f_stat": sw_f,
                "f_pvalue": sw_fp,
            },
        ]
    )


def plot_residuals(ols, n_countries: int, output_path: Path) -> plt.Figure:
    bp_lm, bp_p, _, _ = het_breuschpagan(ols.resid, ols.model.exog)
    p_text = "p < 0.001" if bp_p < 0.001 else f"p = {bp_p:.3f}"

    fig, ax = plt.subplots(figsize=(8.5, 5.2), dpi=200)
    ax.scatter(
        ols.fittedvalues,
        ols.resid,
        alpha=0.65,
        s=36,
        color="#2B5B84",
        edgecolors="white",
        linewidths=0.4,
    )
    ax.axhline(0, color="#C44E52", linestyle="--", linewidth=1.3, label="Zero residual")
    ax.set_xlabel("Fitted ln(Price)", fontsize=11)
    ax.set_ylabel("OLS residuals (log price)", fontsize=11)
    ax.set_title(
        "Residuals vs. Fitted Values (Main Model)",
        fontsize=13,
        fontweight="bold",
        pad=18,
    )
    ax.text(
        0.5,
        1.015,
        f"N = {int(ols.nobs)} resorts, {n_countries} countries · Breusch–Pagan: LM = {bp_lm:.1f} ({p_text})",
        transform=ax.transAxes,
        ha="center",
        va="bottom",
        fontsize=9.5,
        color="#555555",
    )
    ax.legend(frameon=True, facecolor="white", edgecolor="#DDDDDD", loc="upper right")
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
        "--se-out", type=Path, help="Save classical vs HC3 SE CSV (default: stdout)"
    )
    parser.add_argument(
        "--tests-out", type=Path, help="Save heteroskedasticity tests CSV (optional)"
    )
    parser.add_argument(
        "--plot-out", type=Path, help="Save residuals-vs-fitted PNG (optional)"
    )
    args = parser.parse_args()

    sample = pd.read_csv(args.sample)
    ols = fit_main(sample)
    n_countries = int(sample["Country"].nunique())

    se_table = compare_se(ols, n_countries)
    if args.se_out:
        args.se_out.parent.mkdir(parents=True, exist_ok=True)
        se_table.to_csv(args.se_out, index=False)
    else:
        se_table.to_csv(sys.stdout, index=False)

    if args.tests_out:
        args.tests_out.parent.mkdir(parents=True, exist_ok=True)
        heteroskedasticity_tests(ols).to_csv(args.tests_out, index=False)

    if args.plot_out:
        plot_residuals(ols, n_countries, args.plot_out)


if __name__ == "__main__":
    main()
