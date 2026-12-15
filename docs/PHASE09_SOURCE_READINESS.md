# Stage 09 — Source readiness and compliance register

This register separates **technical availability** from **permission to use data**. `CONDITIONAL` is not production acceptance. Live acceptance requires a successful deployment-side connection, a documented owner/terms basis, provenance, coverage and freshness checks, and retained evidence.

| Capability | Candidate source | Current status | Acceptance evidence required |
|---|---|---|---|
| 96 News and disclosures | Licensed RSS/Atom feeds; CODAL issuer disclosures; TSETMC REST documentation for market context | CONDITIONAL | Exact feed/API URL, owner, reuse terms, successful live fetch, timestamps, dedup and source-health history |
| 97 Social networks | X official API; Reddit Data API subject to rights | AWAITING_CREDENTIALS_AND_RIGHTS / RESTRICTED_PENDING_RIGHTS | Credentials, approved tier/use case, rights review, retention/deletion policy and live API evidence |
| 97 Telegram | No broad public-channel collector | BLOCKED_FOR_GENERAL_AI_AGGREGATION | Only reconsider a narrowly scoped exception with explicit, informed, affirmative and continuing consent from every relevant user |
| 98 Investor surveys | Licensed survey provider or directly collected survey | AWAITING_SOURCE | Population, sampling frame, sample size, field dates, wording, weighting and raw result provenance |
| 99 Fund flows | FIPIRAN fund services as a conditional candidate | CONDITIONAL | Validate endpoint stability/terms; preserve issue and cancellation units, NAV date, currency/unit, fund identity; do not mislabel unit flows as cash flows |
| 100 Trader positioning | Licensed provider or authoritative exchange publication | AWAITING_SOURCE | Participant coverage, methodology, instrument, timestamp, revisions and source rights |
| 104 Earnings calls | Issuer/rightsholder-authorized or licensed transcripts | AWAITING_SOURCE | Transcript rights, event date, speaker labels, prepared remarks/Q&A segmentation and version hash |
| 105 Financial NLP/LLM | Configured model provider with an approved data-processing basis | CONDITIONAL | Provider, model/version, endpoint, data-retention terms, prompt/output provenance, privacy and reproducibility tests |
| 106 Confidence calibration | Independently labeled historical observations | AWAITING_LABELED_DATA | Labeling protocol, time split, sample coverage, class balance, Brier/ECE and drift monitoring |

## Important source constraints

- TSETMC's newer REST service is referenced at `https://api.tsetmc.com/docs/`; verify current access, terms, endpoint coverage and rate limits in the deployment environment. Community endpoint maps are not official specifications.
- FIPIRAN service adapters publicly describe fund comparison, fund detail and NAV-history endpoints. This is evidence of candidate datasets, not an API SLA or blanket data-reuse license. Subscription/redemption units are not automatically equivalent to cash flows.
- Reddit Data API terms restrict use of user content beyond the permitted app use and expressly do not grant model-training rights without rightsholder permission. API credentials alone are insufficient.
- Telegram's content licensing terms prohibit scraping, indexing, harvesting, aggregation or AI/ML use of platform content, except a narrow exception requiring explicit, informed, affirmative and continuing consent from every relevant user for the specific content/context. Therefore general channel scraping is excluded.
- No survey, positioning or transcript source is marked live until a named provider and lawful access evidence are supplied and tested.

## Deployment acceptance checklist

1. Register exact provider, owner, URL, source type, terms URL, credential environment-variable names and limitations.
2. Test DNS/TLS/HTTP, authentication, rate limits, pagination, retries, timeouts and schema drift without bypassing access controls.
3. Persist raw payload hash, source ID, external ID, publication time, collection time, timezone, URL and parser version.
4. Measure coverage, freshness, missingness, duplicate rate and provider outages.
5. Verify deletion/retention obligations and whether derived sentiment/NER/LLM processing is permitted.
6. Keep each unavailable source at `AWAITING_SOURCE`; never substitute synthetic records.

## Evidence references

- TSETMC REST announcement and documentation pointer: https://www.tasnimnews.ir/fa/news/1404/10/06/3481080/نسخه-جدید-وب-سرویس-tsetmc-منتشر-شد
- FIPIRAN service adapter documentation (third-party adapter; validate independently): https://mcp.quantio.ir/adapters/fipiran
- Reddit Data API Terms: https://redditinc.com/policies/data-api-terms
- Telegram Content Licensing Terms: https://telegram.org/tos/content-licensing
