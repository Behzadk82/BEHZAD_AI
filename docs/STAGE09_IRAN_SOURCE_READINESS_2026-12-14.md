# Stage 09 — Iran market source readiness (reviewed 2026-12-14)

## Decision rule

This is a candidate register, not an assertion that any endpoint is currently reachable or licensed for automated reuse. Every source remains blocked until its publisher/API terms, permitted use, retention, endpoint behavior and provenance are reviewed and recorded with `update_source_rights`. Only then may a runtime check be attempted. Do not treat successful HTTP access as permission to retain or process content.

## Candidate sources

| Capability | Candidate | Evidence and intended use | Limitations / acceptance gate |
|---|---|---|---|
| 96 — News and disclosures | BourseNews RSS `https://www.boursenews.ir/fa/rss/allnews` | Third-party RSS directory lists this feed for BourseNews. | Candidate only; verify feed response, publisher identity, terms, retention and coverage in Termux. |
| 96 — News and disclosures | Nabz-e Bourse RSS `https://nabzebourse.com/fa/rss/allnews` | Third-party RSS directory lists a market-news feed. | Candidate only; verify response and rights. |
| 96 — News and disclosures | BoursePress RSS `https://boursepress.ir/rss/feeds/latest` | Third-party RSS directory lists the publisher's latest-news feed. | Candidate only; verify response and rights. |
| 96 — News and disclosures | PoolNews Bourse RSS `https://poollnews.ir/category/بازارهای-مالی/بازار-بورس/feed/` | Publisher's RSS page lists a dedicated stock-market category feed. | Candidate only; verify response and rights. |
| 96 — Issuer disclosures | CODAL search API `https://search.codal.ir/api/search/v2/q` | Technical source references identify the public search endpoint and its filing identifiers/attachments. | Issuer disclosures are not independent news. API request shape, endpoint stability, terms and permitted reuse must be confirmed. Current generic RSS/JSON GET runtime is not a CODAL POST adapter. |
| 99 — Fund data | FIPIRAN services, `https://fipiran.ir/services` | Secondary adapter documentation identifies `fundcompare`, `getfund`, and `getfundchart`; fields include NAV, assets, units and issue/cancel units. | Do not label NAV/unit changes as cash flow. Persist as unit-change or NAV-derived observations unless true subscriptions/redemptions are documented. Endpoint and reuse terms require verification. |
| 100 — Positioning proxy | TSETMC public API surface `https://cdn.tsetmc.com/api` | Technical references describe real/legal investor flow endpoints. | Real/legal flow is an investor-flow proxy, not a complete futures/derivatives positioning dataset. Endpoint is described as undocumented by independent technical references; validate terms and schema. |
| 97 — Social | X / Reddit official APIs | Possible only under current approved API tier and applicable content/data rights. | No credentials or approved tier are configured. Block until rights review. |
| 97 — Social | Telegram | No general public-channel harvesting. | Keep blocked unless every relevant user has explicit, continuing, context-specific consent satisfying the applicable terms. |
| 98 — Surveys | Licensed survey provider or BEHZAD_AI's own documented survey | A valid sample frame, question wording, field dates and weighting method are mandatory. | No validated source configured. Do not invent investor survey values. |
| 100 — Positioning | Licensed exchange/derivatives positioning dataset | Needs instrument coverage, participant definition, methodology, timestamp and revision policy. | No verified consolidated feed identified. Do not infer this from real/legal flow. |
| 104 — Earnings calls | Issuer or transcript-rightsholder source | Transcript needs version, speaker/section metadata and reuse rights. | Ordinary CODAL disclosures are not earnings-call transcripts. No authorized corpus is configured. |

## What the sources establish

- Third-party technical references identify `https://search.codal.ir/api/search/v2/q` as a working CODAL search API and distinguish filings/attachments from the public site templates. This is useful technical evidence, not an official service-level or reuse-rights guarantee.
- Secondary FIPIRAN adapter documentation lists `POST /services/fund/fundcompare`, `GET /services/fund/getfund`, and `GET /services/chart/getfundchart`. Its documented data includes NAV, AUM and issue/cancel units; it does not justify silently treating NAV changes as cash flow.
- Independent TSETMC endpoint documentation describes real/legal flow and market-watch APIs, but explicitly notes the public CDN endpoints are not documented and may change. Treat them as conditional technical sources, not a legal authorization.
- Publisher RSS directories list candidate BourseNews, Nabz-e Bourse and BoursePress feeds. These listings help discover endpoints only; the publisher's own terms govern use.

## Operational acceptance checklist

1. Register the source with a stable source ID and exact endpoint.
2. Review the publisher's current terms and document the specific access basis and permitted derived use.
3. Set a retention policy and review timestamp using `MarketSentimentService.update_source_rights`.
4. Confirm the operator's rights review with `terms_verified=True` at check time; social sources additionally require platform-specific rights confirmation.
5. Run a bounded source check from Termux; preserve HTTP status, latency, bytes, record count, response hash and error.
6. Inspect actual records for publication time, URL/external ID, Persian normalization, duplicate rate, missingness and source coverage.
7. Validate a representative manually labelled corpus before accepting sentiment, NER or calibration metrics.
8. Record unresolved capabilities as `AWAITING_SOURCE`; no synthetic data may satisfy these gates.

## References

- BourseNews RSS directory listing: https://feeder.co/discover/cf7cef810a/boursenews-ir
- Nabz-e Bourse RSS directory listing: https://feeder.co/discover/fed8e2f4b6/nabzebourse-com
- BoursePress RSS directory listing: https://feeder.co/discover/7cd35da95f/boursepress-ir-companies
- PoolNews publisher RSS page: https://poollnews.ir/rss/
- CODAL endpoint technical reference: https://github.com/msmahdinejad/iran-bourse-mcp/blob/main/docs/DATA_SOURCES.md
- FIPIRAN endpoint technical reference: https://mcp.quantio.ir/adapters/fipiran
- TSETMC endpoint technical reference: https://github.com/msmahdinejad/iran-bourse-mcp/blob/main/docs/DATA_SOURCES.md
