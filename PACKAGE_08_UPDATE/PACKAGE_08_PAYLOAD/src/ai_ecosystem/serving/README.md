# Model serving boundary

The optional FastAPI app serves only models registered in process memory. It does not read market data, write SQLite/PostgreSQL, load arbitrary model files, or accept model uploads. Register a trusted model in `src.ai_ecosystem.serving.registry.registry` from controlled application startup. Persistence, authentication, authorization, rate limiting, model artifact loading and project-core integration are deferred to the integration phase.
