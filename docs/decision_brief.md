# Decision brief: where should the next 100 chargers go?

Prepared by Dhakshitha Mohan Rao · December 2026 · ChargeGap Germany v1.0 (synthetic sample data)

**For:** the expansion team of a charging operator, or a state-level planning office.
**Decision:** where to place the next 100 public fast chargers (150 kW each) in 2026.

## Recommendation

Spread the 100 chargers over about 40 districts instead of concentrating them. The largest single allocations go to Berlin (10), Bremen (8), Region Hannover (7), and Groß-Gerau, Leipzig and Essen (5 each). That adds 15 MW of fast charging for about €12 million (at €120,000 per charger) in districts where 15.4 million people live, and moves 11 districts out of the top-20 gap list.

## Why these districts

The 2026 gap ranking is led by Berlin, Region Hannover, Groß-Gerau, Freyung-Grafenau and Altmarkkreis Salzwedel. Berlin's gap comes from many apartments (little home charging). Groß-Gerau and Hannover add motorway corridor traffic. The rural districts have very little fast charging per EV. Berlin stays in the top 20 in 92% of forecast draws, so the ranking is not a forecasting accident.

## How sure are we?

- The ranking is robust to the weights: across 243 settings the median top-20 overlap is 90%.
- The EV forecasts are uncertain: 80% intervals were too narrow in the backtest, so treat 2027-2028 figures as indicative.
- **In a backtest, a simple "kW per EV" ranking predicted where capacity was later built better than this score.** Use the score to see *why* a district has a gap and to compare AC vs DC needs; cross-check the shortlist with kW per EV.

## What this does not tell you

It measures availability, not use; it does not check grid connections, land or permits; and these numbers come from a synthetic sample. Run it on real data (`data_source: raw`) before acting.
