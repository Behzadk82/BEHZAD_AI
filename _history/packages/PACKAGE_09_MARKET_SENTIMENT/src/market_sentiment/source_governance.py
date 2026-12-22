"""Conservative source-readiness and platform-use policy for Stage 09."""
from dataclasses import dataclass, asdict
from typing import Optional

@dataclass(frozen=True)
class SourceAssessment:
    source_key: str
    capability_id: int
    status: str
    access_mode: str
    evidence_url: Optional[str]
    required_credentials: tuple = ()
    constraints: tuple = ()
    notes: str = ""

# Status describes evidence/readiness, not whether a user's account has access.
SOURCE_REGISTER = (
    SourceAssessment("tsetmc_rest", 96, "CONDITIONAL", "documented_api",
        "https://api.tsetmc.com/docs/", (),
        ("Use documented REST endpoints only", "Verify terms, authentication, rate limits and coverage before production"),
        "TSETMC REST documentation is referenced by the exchange-technology announcement; it is a market-data source, not a news sentiment feed."),
    SourceAssessment("codal_disclosures", 96, "CONDITIONAL", "public_disclosure_api",
        "https://search.codal.ir/", (),
        ("Treat filings as issuer disclosures, not independent news", "Preserve tracking number, publish time and attachment provenance"),
        "Useful for event/disclosure sentiment enrichment; live endpoint behavior and permitted reuse must be verified in deployment."),
    SourceAssessment("fipiran_fund_metrics", 99, "CONDITIONAL", "public_service_endpoints",
        "https://fipiran.ir/", (),
        ("Validate endpoint stability and permitted reuse", "Distinguish NAV, subscriptions/redemptions and actual cash flow", "Retain unit, currency, date and fund identifier"),
        "Public adapter documentation describes fundcompare/getfund/getfundchart services and daily issue/cancel units; no formal public API SLA was verified."),
    SourceAssessment("x_api", 97, "AWAITING_CREDENTIALS_AND_RIGHTS", "official_api",
        "https://developer.x.com/", ("X_API_BEARER_TOKEN",),
        ("Use approved API tier and current developer terms", "Confirm content retention and NLP/derived-data rights"),
        "No credential or approved access tier has been supplied in the project environment."),
    SourceAssessment("reddit_data_api", 97, "RESTRICTED_PENDING_RIGHTS", "official_api",
        "https://redditinc.com/policies/data-api-terms", ("REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"),
        ("Use OAuth and approved use case", "Do not train models on user content without rightsholder permission", "Respect deletion and retention requirements"),
        "API access alone does not grant unrestricted rights to modify, retain or use user content for model development."),
    SourceAssessment("telegram_content", 97, "BLOCKED_FOR_GENERAL_AI_AGGREGATION", "official_api_only_with_exception",
        "https://telegram.org/tos/content-licensing", (),
        ("Do not scrape, index, harvest or aggregate platform content for AI/ML", "Exception requires explicit, informed, affirmative and continuing consent from every relevant user, scoped to the specific content/context"),
        "Do not implement broad public-channel collection for BEHZAD_AI sentiment. Reassess only if the narrowly scoped consent exception is demonstrably satisfied."),
    SourceAssessment("investor_surveys", 98, "AWAITING_SOURCE", "licensed_dataset_or_direct_collection",
        None, (),
        ("Require population, sampling frame, sample size, field dates, question wording and weighting method",),
        "No validated survey provider or licensed dataset is configured."),
    SourceAssessment("trader_positioning", 100, "AWAITING_SOURCE", "licensed_dataset_or_exchange_publication",
        None, (),
        ("Require instrument coverage, participant definition, methodology, timestamp and revision policy",),
        "No authoritative consolidated trader-positioning feed has been evidenced."),
    SourceAssessment("earnings_call_transcripts", 104, "AWAITING_SOURCE", "issuer_or_rightsholder_authorized",
        None, (),
        ("Require issuer/rightsholder authorization or a licensed transcript provider", "Preserve speaker, section, event date and transcript version"),
        "Do not infer transcript availability from ordinary issuer filings."),
    SourceAssessment("boursenews_rss", 96, "CANDIDATE_UNVERIFIED_TERMS", "publisher_rss",
        "https://www.boursenews.ir/fa/rss/allnews", (),
        ("Verify publisher terms and automated reuse rights", "RSS endpoint reported by a third-party feed directory; test in deployment", "Retain article URL and publication timestamp"),
        "Candidate financial-news feed; discovery evidence is secondary, not a publisher authorization."),
    SourceAssessment("nabzebourse_rss", 96, "CANDIDATE_UNVERIFIED_TERMS", "publisher_rss",
        "https://nabzebourse.com/fa/rss/allnews", (),
        ("Verify publisher terms and automated reuse rights", "RSS endpoint reported by a third-party feed directory; test in deployment", "Retain article URL and publication timestamp"),
        "Candidate market-news feed; no live endpoint or reuse-rights acceptance is asserted."),
    SourceAssessment("boursepress_rss", 96, "CANDIDATE_UNVERIFIED_TERMS", "publisher_rss",
        "https://boursepress.ir/rss/feeds/latest", (),
        ("Verify publisher terms and automated reuse rights", "RSS endpoint reported by a third-party feed directory; test in deployment"),
        "Candidate market-news feed; no live endpoint or reuse-rights acceptance is asserted."),
    SourceAssessment("poolnews_bourse_rss", 96, "CANDIDATE_UNVERIFIED_TERMS", "publisher_rss",
        "https://poollnews.ir/category/بازارهای-مالی/بازار-بورس/feed/", (),
        ("Verify publisher terms and automated reuse rights", "RSS endpoint reported by publisher RSS directory; test in deployment"),
        "Candidate market-news feed; no live endpoint or reuse-rights acceptance is asserted."),
)


def source_readiness_report():
    return [asdict(x) for x in SOURCE_REGISTER]


def assess_social_use(platform: str, *, purpose: str = "sentiment_analysis",
                      rights_confirmed: bool = False,
                      individual_consent: bool = False,
                      consent_scope_matches: bool = False) -> dict:
    """Fail closed for platform content where rights are not established."""
    p = platform.strip().lower()
    if p == "telegram":
        allowed = bool(rights_confirmed and individual_consent and consent_scope_matches)
        return {"allowed": allowed, "status": "CONDITIONAL_EXCEPTION" if allowed else "BLOCKED",
                "reason": "Telegram's AI/content terms require explicit continuing consent from each relevant user, scoped to the specific content/context; general scraping or aggregation is prohibited."}
    if p == "reddit":
        allowed = bool(rights_confirmed)
        return {"allowed": allowed, "status": "CONDITIONAL" if allowed else "AWAITING_RIGHTSHOLDER_PERMISSION",
                "reason": "Reddit Data API terms do not grant unrestricted rights to modify or use user content for model training; obtain applicable rightsholder permission and follow API terms."}
    if p == "x":
        allowed = bool(rights_confirmed)
        return {"allowed": allowed, "status": "CONDITIONAL" if allowed else "AWAITING_TERMS_AND_RIGHTS_REVIEW",
                "reason": "Use only an approved official API tier after reviewing current developer terms, permitted use, retention and derived-data restrictions."}
    return {"allowed": False, "status": "UNASSESSED_PLATFORM", "reason": "No platform-specific rights assessment exists; fail closed until reviewed."}
