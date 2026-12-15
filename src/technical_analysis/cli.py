"""CLI for Stage 03 technical-analysis catalog and database health."""
import argparse
import json
from .service import TechnicalAnalysisService
from .catalog import capability_catalog, acceptance_catalog


def main():
    parser = argparse.ArgumentParser(description="BEHZAD_AI Stage 03 technical analysis")
    parser.add_argument("command", choices=["init", "health", "catalog"])
    args = parser.parse_args()
    if args.command == "catalog":
        print(json.dumps({"capabilities": capability_catalog(), "acceptance": acceptance_catalog()}, ensure_ascii=False, indent=2))
        return 0
    service = TechnicalAnalysisService()
    if args.command == "init":
        applied = service.initialize()
        print(json.dumps({"applied_migrations": applied, "database": str(service.db.path)}, ensure_ascii=False, indent=2))
        return 0
    health = service.db.health_check()
    analysis = bool(service.db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='technical_analysis_runs'"))
    result = {"database": health, "analysis_table": analysis,
              "provenance_storage": "embedded_in_technical_analysis_runs.result_json",
              "capability_count": len(capability_catalog()), "acceptance": acceptance_catalog()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if health.get("ok") and analysis else 1


if __name__ == "__main__":
    raise SystemExit(main())
