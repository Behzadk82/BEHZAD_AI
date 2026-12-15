"""Optional FastAPI application factory for BEHZAD_AI ML metrics."""
from .ml_pipeline import create_fastapi_app
app = create_fastapi_app()
