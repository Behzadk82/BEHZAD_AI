# BEHZAD_AI — Stage 08: AI/ML Ecosystem (Implementation V2)

## Scope

Stage 08 covers roadmap references **74–95** and the complete user-defined ecosystem inventory of **211 records in 18 categories**. Every catalog record retains its independent `AI08-...` identifier. Repeated names are not collapsed; the two ONNX Runtime references share an implementation group but remain distinct references.

## Architecture boundary

This package completes the Stage 08 capability layer before project integration:

- Read-only inventory and runtime profile planner for 211 components.
- Lazy adapters for classical ML estimators, XGBoost, LightGBM and CatBoost.
- Optional PyTorch MLP, CNN1D, LSTM, GRU, Transformer encoder, TFT-style temporal fusion encoder, Autoencoder and VAE architectures.
- Optional Gymnasium / Stable-Baselines3 RL adapter.
- Feature variance screening, correlation pruning and model importance extraction.
- Chronological holdout, expanding walk-forward and purged time splits.
- Regression/classification metrics, chronological training workflow, expanding walk-forward evaluation, rule-based market regime labels, PSI and standardized mean-shift drift diagnostics.
- Model-health alert decision rules.
- Explicit SHAP/LIME, Optuna and AutoML integrations.
- In-memory inference registry, optional FastAPI serving boundary, and a presentational React/TypeScript model-health dashboard.
- CPU Docker image and Compose definition with persistence and market-data connections explicitly disabled.

## Component taxonomy

Each of the 211 catalog records now includes artifact kind, Persian category purpose, BEHZAD_AI role, roadmap references, install strategy, runtime profile status for Termux ARM64 / Linux CPU / Linux GPU / Cloud, activation requirements, and an explicit non-installed/non-verified state.

Artifact kinds distinguish Python libraries, native dependencies, GPU runtimes, managed services, developer tools, service runtimes and frameworks/benchmarks. Standards, laws, benchmarks, IDEs, hardware drivers and managed cloud services must never be treated as ordinary pip packages.

## Runtime profiles

- `termux_arm64`: no bulk installation; preserve the Android development environment and use the dependency-light catalog/core layer.
- `linux_cpu`: optional CPU scientific and ML stack; verify Python version and wheel availability before installation.
- `linux_gpu`: install only after matching the exact NVIDIA driver, CUDA, cuDNN, framework and hardware matrix.
- `cloud`: account, IAM, region, network, secrets and cost review are prerequisites.

Profile planning is descriptive only. This package does not execute pip, apt, conda, Docker, cloud provisioning or model downloads.

## Model and evaluation contracts

- Market time series use chronological, expanding-window or purged splits; random shuffle is not the default.
- Feature transformations must be fitted on training data only. Missing values are not silently fabricated.
- Model cards include dataset fingerprint, feature names, parameters, code version, random seed, environment and limitations.
- Market regime classification is a transparent rolling-return/volatility diagnostic, not a predictive label or investment signal.
- Drift monitoring returns PSI and standardized mean-shift diagnostics. Thresholds are explicit and configurable.
- SHAP/LIME, AutoML, GPU and cloud integrations fail explicitly when optional dependencies or infrastructure are absent.

## Deferred by user-approved sequence

The following are deliberately not performed in this implementation package:

1. Connection to BEHZAD_AI market-data providers or upstream stages.
2. Writing AI/ML artifacts, telemetry or results to SQLite or another database.
3. Integration with the central orchestrator and production data contracts.
4. Running unit, integration, operational or live-data tests.
5. Deploying Docker, provisioning PostgreSQL/TimescaleDB, or connecting cloud services.

Those are the next phase after implementation review. The presence of code or configuration is not acceptance evidence.

## Roadmap mapping

See `src/ai_ecosystem/catalog.json` → `roadmap_coverage` for an item-by-item map of references 74–95 and the corresponding module or deferred integration boundary.

### TFT boundary

The included TFT-style encoder provides variable selection, gated residual blocks, recurrent local processing and multi-head temporal attention for observed continuous covariates. It does not claim the full original TFT paper's static categorical context and quantile forecasting workflow; those require explicit upstream feature contracts and belong to the subsequent data/model integration acceptance.

## Final project integration layer
The unified final package adds `project_integration.py` and `project_dashboard.py` to connect this capability layer to the existing central SQLite observation and artifact tables. Real training requires explicit field mapping and source-backed rows. The optional persistent FastAPI adapter and React dashboard container are included, but deployment/build acceptance remains separate. No second Termux database is created.
