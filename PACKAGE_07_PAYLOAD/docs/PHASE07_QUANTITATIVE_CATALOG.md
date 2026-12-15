# Stage 07 — Quantitative, statistical and cycle models

Scope is roadmap items 63–73: AR/MA/ARMA/ARIMA/SARIMA; GARCH/EGARCH/GJR-GARCH; VAR/VECM and cointegration diagnostics; PCA/factor/PCR; Markov/HMM regimes; Kalman filtering; EVT/copula; Bayesian estimation; panel and cross-sectional models.

## Implementation contract

- Inputs must be finite numeric observations with explicit series alignment. Unequal lengths, insufficient samples, invalid variance parameters and singular regressions fail explicitly.
- `src.quantitative.engine` is dependency-free and exposes callable primitives. `QuantitativeRepository` persists outputs in the central SQLite database with model ID, input reference, status and timestamp.
- Methods that are not full inferential implementations disclose their limits in returned metadata. In particular: ARMA/ARIMA and GARCH use conditional/initialization estimates, VECM rank is supplied rather than tested, cointegration returns a diagnostic without ADF critical values, PCA factor analysis is an initialization, HMM is a Gaussian-mixture regime approximation, EVT is a method-of-moments tail estimate, and copula correlation is a rank proxy.
- No external market data is synthesized. Source-dependent execution remains `Awaiting_source` until a validated, timestamped dataset is connected.

## Acceptance

Package tests validate each model family, persistence schema, finite output, invalid-input rejection, and explicit partial/limitation metadata. Real-market out-of-sample validation remains separate from unit tests and is not claimed by package installation.
