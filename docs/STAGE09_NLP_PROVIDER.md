# Stage 09 — Financial NLP provider adapter

Configure `BEHZAD_STAGE09_LLM_BASE_URL` (HTTPS OpenAI-compatible API base, usually ending in `/v1`), `BEHZAD_STAGE09_LLM_API_KEY`, `BEHZAD_STAGE09_LLM_MODEL`, and optionally `BEHZAD_STAGE09_LLM_PROVIDER`.

Call `MarketSentimentService.analyze_financial_text_with_provider(text, data_processing_approved=True)` only after the deployment operator has reviewed provider retention, data processing, jurisdiction, and reuse terms. The default is fail-closed. The adapter requires structured JSON, bounds input and response sizes, validates sentiment/confidence, and stores model/prompt provenance and hashes. Raw input text and API credentials are not persisted.

The provider call is audited in `market_sentiment_llm_execution_runs`; accepted structured output and provenance are stored in `market_sentiment_llm_runs`. The service persists hashes and validated result fields, not the submitted raw prompt. A provider adapter is not a provider credential, legal approval, or evidence of live source acceptance.
