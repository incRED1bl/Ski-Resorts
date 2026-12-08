# OLS Assumption Diagnostics and Standard Errors (Main Model)

The script [`scripts/diagnose_ols.py`](../scripts/diagnose_ols.py) takes the prepared sample CSV from [issue #2](https://github.com/incRED1bl/Ski-Resorts/issues/2) and checks Gauss–Markov assumptions for the main model from #5:

$$
\ln P_i = \alpha_1 + \beta_1 \ln L_i + \gamma V_i + \delta_{c(i)} + \varepsilon_i.
$$

## How to Run

From the repository root, where `sample.csv` is the agreed sample from #2:

```bash
uv sync --locked
uv run python scripts/diagnose_ols.py sample.csv \
  --se-out ols-se-comparison.csv \
  --tests-out het-tests.csv \
  --plot-out figures/residuals_vs_fitted.png
```

Without `--se-out`, the SE comparison table is printed to `stdout`. `--tests-out` and `--plot-out` are written only when specified.

## Residuals vs. Fitted Values

The figures below are computed on the preliminary sample built using the rules in [`data/README.md`](../data/README.md) (**N = 478 resorts, 25 countries**, `df_resid = 451`). Once #2 is merged, the same command reproduces the final tables and plot.

![Residuals vs. Fitted Values (Main Model)](../figures/residuals_vs_fitted.png)

Residual spread is clearly non-constant: residuals are tightly clustered in the middle range ($\widehat{\ln P} \in [3.8, 4.2]$) and fan out noticeably at both ends, especially for $\widehat{\ln P} > 4.2$ (predominantly US resorts).

## Heteroskedasticity Tests

Because the main model includes 24 country dummy variables, a full White test with all pairwise dummy interactions is degenerate. Instead, we run the studentized **Breusch–Pagan test** (on all regressors) and **Wooldridge's special White test** (on $\hat y$ and $\hat y^2$):

| Test | LM statistic | df | LM p-value | F statistic | F p-value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Breusch–Pagan (full $X$) | 124.76 | 26 | $7.24 \times 10^{-15}$ | 6.13 | $1.42 \times 10^{-17}$ |
| Special White ($\hat y, \hat y^2$) | 36.14 | 2 | $1.42 \times 10^{-8}$ | 19.43 | $7.78 \times 10^{-9}$ |

**Test result:** homoskedasticity is strongly rejected at any conventional significance level ($p < 0.001$ in both tests). Classical (homoskedastic) OLS standard errors are invalid here.

## Classical vs. HC3 Standard Errors for $\hat\beta_1$

The point estimate on $\ln(\text{Total slopes})$ is identical ($\hat\beta_1 = 0.1251$), while the standard error, 95% CI, and p-value change substantially:

| SE type | $\hat\beta_1$ | SE | 95% CI | Two-sided p-value | One-sided p-value ($H_1: \beta_1 > 0$) |
| --- | ---: | ---: | --- | ---: | ---: |
| Classical OLS | 0.1251 | 0.0109 | `[0.1037, 0.1465]` | $6.02 \times 10^{-27}$ | $3.01 \times 10^{-27}$ |
| Robust **HC3** | 0.1251 | 0.0193 | `[0.0872, 0.1629]` | $9.34 \times 10^{-11}$ | $4.67 \times 10^{-11}$ |

**Does the statistical conclusion change?**

No — the qualitative conclusion holds. Switching to HC3 increases the standard error by **1.77×** (+77%) and widens the 95% CI from `[0.1037, 0.1465]` to `[0.0872, 0.1629]` (for a 10% difference in slope length, `[0.83%, 1.56%]` vs. `[0.99%, 1.41%]`). The interval remains strictly above zero ($p < 0.001$), so $H_0: \beta_1 \le 0$ is still decisively rejected.

## Remaining Debatable Assumptions

HC3 fixes inference under heteroskedasticity, but other classical assumptions remain open to question:

1. **Zero conditional mean / exogeneity ($E[\varepsilon_i \mid X] = 0$) — the key limitation.** Even within the same country and at the same vertical drop, unobserved resort attributes (lift quality and capacity, snow reliability, proximity to major cities, brand prestige, local demand) correlate with both slope length and pass prices. Reverse causality is also plausible if higher pass revenues finance slope expansion. Therefore $\hat\beta_1$ captures a conditional association rather than a causal effect.
2. **Functional form linearity.** At the upper end of fitted values ($\widehat{\ln P} > 4.4$), residuals are systematically positive, suggesting possible nonlinearity or omitted functional terms in the log-linear specification.
3. **Error independence (within-country / ski-area clustering).** Resorts within the same country — and especially within the same interconnected ski domain (e.g., multiple entries for Les 3 Vallées in France) — share regional pricing shocks. HC3 corrects for individual-level heteroskedasticity, not within-cluster correlation.
4. **High leverage in small countries.** In countries with only two resorts, each resort carries high leverage ($h_{ii} \ge 0.5$), which is why HC3 (scaling squared residuals by $(1 - h_{ii})^{-2}$) is noticeably more conservative than classical SEs. Sensitivity to country composition and influential resorts is checked in [issue #7](https://github.com/incRED1bl/Ski-Resorts/issues/7).

## Speaker Note for Defense

"For the main model, we plotted residuals against fitted values and ran a Breusch–Pagan test: homoskedasticity is strongly rejected ($LM = 124.8, p < 0.001$), with residual dispersion widening visibly for higher-priced resorts. Recalculating inference with HC3 robust standard errors increases the SE on log slope length by 1.77×, from 0.0109 to 0.0193, widening the 95% CI to `[0.087, 0.163]`. The positive association remains highly significant ($p < 0.001$), but causal interpretation is still limited by unobserved resort quality, potential within-country error clustering, and possible nonlinearity."
