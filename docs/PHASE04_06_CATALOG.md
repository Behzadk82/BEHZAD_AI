# Phase 04–06 Capability Catalog

| Ref | Capability | Inputs | Output | Constraint |
|---|---|---|---|---|
| P04-01 | Financial statement ratios | income, balance sheet, cash flow | margins, liquidity, leverage, returns | missing/zero denominators yield null |
| P04-02 | Financial screening | ratios and FCF | descriptive flags | not an audit or credit rating |
| P04-03 | EPS / DPS | earnings, dividends, shares | per-share values | requires share count |
| P05-01 | DCF | FCFF/FCFE, discount rate, terminal assumption | intrinsic value | cash flow and rate basis must match |
| P05-02 | DDM | next dividend, cost of equity, growth | per-share value | cost of equity > growth |
| P05-03 | Relative valuation | metric and peer multiple | implied value | peer selection external |
| P05-04 | NAV | assets, liabilities, shares | NAV/share | assets independently sourced |
| P05-05 | Sensitivity | cash flows, rates, growth | scenario matrix | assumptions explicit |
| P06-01 | Real interest rate | nominal rate, inflation | Fisher approximation | same frequency |
| P06-02 | YoY change | time series and lag | percentage change | caller controls date/frequency alignment |
| P06-03 | Cross-market correlation | aligned returns/series | correlation | aligned observations |
| P06-04 | Rolling correlation | aligned series, window | rolling coefficient | window >= 2 |
| P06-05 | Beta | asset and benchmark returns | beta | matched return frequency |

Migration creates one deduplicated artifact table for fundamental, valuation, macro and industry research.
