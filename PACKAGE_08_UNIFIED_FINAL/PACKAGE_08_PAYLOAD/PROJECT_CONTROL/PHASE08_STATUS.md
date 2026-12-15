# Stage 08 — AI/ML Ecosystem (Unified Final Package)

- Roadmap coverage: references 74–95 (22 items).
- Ecosystem inventory: 211 independently identified components / 18 categories.
- Runtime profiles: Termux ARM64, Linux CPU, Linux GPU, Cloud.
- Implementation layer: classical ML, optional deep-learning/RL adapters, feature selection, explainability, AutoML/tuning boundaries, chronological evaluation, regime/drift diagnostics, monitoring, serving and dashboard.
- Project integration: explicit read from central `market_observations`; model artifacts and evaluation/monitoring metadata persist through the existing `QuantAISentimentService` in the same central SQLite database; persistent dashboard data adapter and optional FastAPI endpoint included.
- Model training requires explicit instrument, observation type, feature keys and target key. No target is inferred and no missing data is fabricated.
- Termux dependencies verified by the operator: NetworkX, Gymnasium, Plotly, NLTK, regex, joblib and tqdm. The installer rechecks them in the selected Python environment.
- Database policy: one central SQLite database in Termux; no additional database and no Stage 08 migration is added by this package.

## Acceptance gates still open
- Real-source acceptance requires a successful training/evaluation run against actual BEHZAD_AI observations with explicit, reviewed feature/target mapping and traceable provenance.
- Infrastructure acceptance requires API deployment and frontend build/run in the supported Linux/server environment, including the production PostgreSQL/TimescaleDB path where applicable.
- GPU, distributed, cloud and unsupported ARM64 components remain classified by their proper execution profiles; catalog presence is not installation evidence.

**Current status: IN_PROGRESS. Stage 09 must not begin until both acceptance gates are closed.**
