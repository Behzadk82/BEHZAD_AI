import pytest
from src.market_intelligence.industry import (
    industry_lifecycle, porter_five_forces, value_chain, swot, pestel,
    market_share, pricing_power, capacity_utilization, export_share,
    input_cost_ratio, concentration_hhi, peer_comparison,
    stakeholder_map, development_pipeline, validate_evidence_record,
    validate_company_observation, company_industry_ratios, peer_benchmark,
    concentration_hhi_percent,
)
from src.market_intelligence.service import MarketIntelligenceService
from src.core.database import Database

EVIDENCE = {"source_id":"src-1", "source_name":"Official filing", "reference":"DOC-001", "observed_at":"2026-01-01T10:00:00+03:30"}


def test_original_industry_capabilities():
    assert industry_lifecycle("growth", ["filing"]) ["verified"]
    assert porter_five_forces(new_entrants=3)["coverage"] == .2
    assert value_chain({"primary":["operations"]})["primary"] == ["operations"]
    assert swot(strengths=["brand"])["strengths"] == ["brand"]
    assert pestel(legal=["regulation"])["legal"] == ["regulation"]
    assert market_share(20,100) == .2
    assert pricing_power(10,-2)["proxy"] == -.2
    assert capacity_utilization(80,100) == .8
    assert export_share(25,100) == .25
    assert input_cost_ratio(30,100) == .3
    assert concentration_hhi([60,40]) == pytest.approx(.52)
    assert peer_comparison({"margin":.2},[{"margin":.1}], ["margin"])["margin"]["peer_count"] == 1
    assert stakeholder_map(customers=["buyers"])["customers"] == ["buyers"]
    assert development_pipeline([{"name":"plant"}])[0]["stage"] == "unknown"


def test_evidence_and_observation_contract():
    assert validate_evidence_record(EVIDENCE)["source_id"] == "src-1"
    obs = validate_company_observation({"entity_id":"co-1", "entity_type":"company", "period":"2025Q4", "source_id":"src-1", "metrics":{"revenue":100,"net_income":10}, "evidence":[EVIDENCE], "currency":"IRR", "unit":"million"})
    assert obs["metrics"]["revenue"] == 100
    with pytest.raises(ValueError):
        validate_evidence_record({"source_id":"x"})
    with pytest.raises(ValueError):
        validate_company_observation({"entity_id":"co-1", "entity_type":"company", "period":"2025", "source_id":"s", "metrics":{"revenue":float('nan')}, "evidence":[EVIDENCE]})


def test_ratios_peer_benchmark_and_hhi():
    ratios = company_industry_ratios({"company_sales":20,"total_market_sales":100,"export_sales":25,"total_sales":100,"input_cost":30,"revenue":100,"actual_output":80,"practical_capacity":100,"net_income":10,"liabilities":50,"assets":100})
    assert ratios["market_share"]["value"] == .2
    assert ratios["capacity_utilization"]["value"] == .8
    bench = peer_benchmark({"margin":.2},[{"margin":.1},{"margin":.3},{"margin":None}], ["margin"])
    assert bench["margin"]["peer_median"] == .2
    assert bench["margin"]["coverage"] == pytest.approx(2/3)
    assert concentration_hhi_percent([60,40]) == 5200
    with pytest.raises(ValueError):
        concentration_hhi_percent([80,30])


def test_industry_persistence_and_analysis(tmp_path):
    schema = tmp_path / "schema"
    schema.mkdir()
    root_schema = __import__('pathlib').Path(__file__).resolve().parents[1] / 'database' / 'schema'
    for file in root_schema.glob('*.sql'):
        (schema / file.name).write_bytes(file.read_bytes())
    db = Database(tmp_path / 'db.sqlite3')
    db.initialize(schema)
    svc = MarketIntelligenceService(db)
    observation = {"entity_id":"co-1", "entity_type":"company", "period":"2025Q4", "source_id":"src-1", "metrics":{"revenue":100,"net_income":10}, "evidence":[EVIDENCE], "currency":"IRR", "unit":"million"}
    first = svc.save_industry_observation(observation)
    second = svc.save_industry_observation(observation)
    assert first["observation_id"] == second["observation_id"]
    history = svc.industry_observation_history("co-1")
    assert len(history) == 1 and history[0]["metrics"]["revenue"] == 100
    run = svc.save_industry_analysis("co-1", "company_profile", "2026-01-02T00:00:00+03:30", [first["observation_id"]], {"method":"peer-reviewed"}, {"summary":"descriptive"}, [EVIDENCE])
    assert run["analysis_id"]
    with pytest.raises(ValueError):
        svc.save_industry_analysis("co-2", "bad", "2026-01-02T00:00:00+03:30", [first["observation_id"]], {}, {}, [EVIDENCE])


def test_industry_metrics_reject_boolean_and_non_finite_values():
    with pytest.raises(ValueError):
        market_share(True, 100)
    with pytest.raises(ValueError):
        porter_five_forces(new_entrants=True)
    with pytest.raises(ValueError):
        concentration_hhi([True, 99])
    with pytest.raises(ValueError):
        pricing_power(float("nan"), 1)
