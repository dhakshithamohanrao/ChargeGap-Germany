# Model card: ChargeGap Germany

Author: Dhakshitha Mohan Rao · Version 1.0 · December 2026

## What it does

Ranks German districts by the gap between the public charging capacity they will need and the capacity they have, separately for AC and fast DC charging, with uncertainty and a plain-language explanation per district. It supports a human planner. **It does not make investment decisions, does not measure charger utilization, and is not a grid or engineering assessment.**

## Intended user and decision

A municipal planner or a charging operator's expansion team deciding "Where should the next 100 chargers go?".

## Components

1. **EV forecast** per district, 1-4 years ahead. Candidates: naive, growth, damped log-trend, LightGBM on next-year log growth, LightGBM with a spatial neighbour feature, hierarchical reconciliation to a national trend, a logistic adoption curve, and an ensemble. The production model is chosen automatically by WAPE on target years up to 2021 only; on this sample that is **LightGBM with the spatial feature**.
2. **Intervals**: sample paths from one-year-ahead out-of-sample residuals (split-conformal style), compounded over the horizon.
3. **Public demand**: forecast EVs (PHEV weighted 0.5) × 2,500 kWh/year × public share, where public share = 0.18 + 0.45 × apartment share; scaled by net commuter inflow; DC need raised on motorway corridors.
4. **Gap score**: required kW minus installed kW, for AC and DC; 60% relative gap (share of need missing) plus 40% absolute gap (scaled), AC weight 0.4, DC weight 0.6 (`config/weights.yaml`).
5. **Rank stability**: share of 400 forecast draws in which a district stays in the top 20.
6. **Siting**: greedy maximum-coverage allocation of a charger budget, valuing each kW by the yearly energy it can serve and by how much of the district's need is still unmet.

## Evaluation (synthetic sample, see `reports/results.md`)

**Forecast accuracy (WAPE, rolling-origin backtest, cut-offs 2019-2023):**

| Model | 1 year | 2 years | 3 years |
|---|---|---|---|
| naive | 32.2% | 60.8% | 77.9% |
| damped log-trend | 20.5% | 24.3% | 25.1% |
| LightGBM | 20.0% | 30.0% | 38.6% |
| LightGBM + spatial (production) | 20.1% | 29.2% | 38.0% |
| hierarchical | 20.1% | 25.3% | 28.4% |
| logistic adoption curve | **17.8%** | **22.1%** | 25.7% |
| ensemble | 19.1% | 23.7% | 26.5% |

The production model won the selection window but not the later test years, where the logistic curve is best. This is reported, not re-tuned. 80% intervals of the production model cover 65%, 60% and 54% of outcomes at 1, 2 and 3 years: **too narrow**, mainly because the 2024 subsidy shock never appears in a calibration window.

**Retrospective validation** (rank with data up to 2019, 2020, 2021; hit = capacity grew faster than 60% of districts in the next 3 years; top 15 flagged; mean over cut-offs with bootstrap 95% intervals):

| Ranking | Hit rate | 95% CI |
|---|---|---|
| Baseline B: kW per EV | **75.6%** | 53-96% |
| Baseline A: EVs per charger | 64.4% | 40-87% |
| Method 2: + housing | 64.4% | 38-84% |
| Method 1: raw EV counts | 62.2% | 36-84% |
| **Method 3: main** | 53.3% | 27-78% |
| Random | 39.7% | 20-60% |

**The main score does not beat the simple baselines on this sample.** Difference to EVs-per-charger: −6.3 points (95% CI −28.9 to +13.3). Why: the 40% absolute-gap term pulls large cities up, while the outcome rewards fast *relative* capacity growth. A weight check on the separate validation cut-off 2018 could not tell weights apart (80% for every setting), so the weights were left unchanged rather than tuned on the test cut-offs.

**Sensitivity**: across 243 weight and assumption settings, the median Spearman correlation with the reference ranking is 0.94 (minimum 0.80) and the median top-20 overlap is 90% (minimum 45%).

**Bias check**: rural and urban districts get the same mean rank (39.6 vs 39.4) and similar forecast error (14.6% vs 14.9% MAPE). Thin-data districts (bottom 25% of EV stock) are *over*-represented in the top 20 (45% vs 26% expected): relative gaps are large where little is installed.

**External benchmark**: against the EU AFIR fleet-based targets (1.3 kW per BEV, 0.8 kW per PHEV) the rank correlation is 0.50 and the top-20 overlap is 50%. AFIR implies 3,732 MW for the sample vs 1,697 MW by ChargeGap, with 682 MW installed.

**Error analysis**: the 20 worst forecasts are all the 2024 policy change. Outside that year, the causes are S-curve slow-downs the model missed, two fleet purchases, and one data error.

## Failure modes

- National shocks (subsidy changes) not seen in training produce large, correlated errors in every district.
- One-off fleet purchases make a district look like it has a demand surge.
- Small districts get large relative gaps from little installed capacity; check absolute numbers too.
- Districts where operators built for strategic or subsidy reasons are "misses" in the retrospective test even when the ranking is sensible.

## Prohibited uses

- Investment or financing decisions about specific sites.
- Any claim about how much chargers are used.
- Grid connection or engineering assessments.
- Publishing rankings of real districts computed on the synthetic sample.

## Caveats

Results above come from synthetic data generated by `scripts/make_sample_data.py` and will differ on real data.
