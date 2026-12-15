# BEHZAD_AI — ML completion package

## Integrated core
`src/quant_ai_sentiment/ml_pipeline.py` extends the existing quant/AI module. It provides explicit missing-data policies, train-only imputation/scaling, deterministic lag/difference feature generation, classification and regression metrics, expanding-window time-series cross-validation, overfitting-gap checks, runtime/RSS benchmarking, reproducibility records, SQLite artifact registry, model monitoring, and optional Optuna/SHAP helpers.

## Metric selection
- Classification: Accuracy, Precision, Recall, F1. Choose the positive class explicitly; inspect class imbalance and confusion counts.
- Regression/forecasting: MAE and RMSE. MAE is scale-linear; RMSE penalizes larger errors more heavily.
- Time series: use chronological expanding-window validation. Random shuffling is not the default and may leak future information.
- Report out-of-sample results separately. A metric calculation alone does not prove a model was trained or validated.

## Termux
The core ML workflow and tests use the Python standard library and existing central SQLite gateway. Install with `bash scripts/install_ml_completion.sh`. Heavy libraries are optional and are not installed automatically on Android.

## Server deployment
- `requirements-ml.txt`: scikit-learn, NumPy, pandas, Optuna, SHAP, psutil.
- `requirements-api.txt`: FastAPI and Uvicorn.
- `requirements-server.txt`: API and psycopg.
- `Dockerfile.ml` and `docker-compose.ml.yml`: server deployment with PostgreSQL/TimescaleDB.
- `server/postgres_init.sql`: model-run metadata and time-series monitoring hypertable.
- `server/postgres_store.py`: optional PostgreSQL adapter.

SQLite remains the sole active local Termux database. PostgreSQL/TimescaleDB are server deployment components; the package does not create a second local Termux database or automatically migrate/duplicate SQLite records.

## Frontend
`frontend/` contains a React + TypeScript starter dashboard with API health check and metric categories. It is a UI scaffold, not a finished production analytics dashboard.

## Optional packages
Install on a compatible workstation/server:
- `pip install -r requirements-ml.txt`
- `pip install -r requirements-api.txt`
- `pip install -r requirements-server.txt`
- `cd frontend && npm install && npm run build`

Optuna and SHAP helpers fail clearly when their optional packages are absent. No sample or synthetic market data is included.
