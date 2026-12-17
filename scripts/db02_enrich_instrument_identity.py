#!/usr/bin/env python3
"""Enrich TSETMC instrument identities from separate info and identity endpoints.

No synthetic values are generated. Unknown fields remain unknown. --apply creates
and verifies a SQLite backup before persisting source payloads through DataService.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.config import load_settings
from src.core.database import Database
from src.core.instrument_identity import InstrumentIdentityService
from src.data.providers import TsetmcProvider
from scripts.db02_identity_coverage import identity_coverage
from src.data.service import DataService

SOURCE_ID = TsetmcProvider.SOURCE_ID


def _unwrap(payload, *envelopes):
    if isinstance(payload, dict):
        for key in (*envelopes, "instrumentInfo", "instrumentIdentity", "instrumentinfo", "data", "result"):
            value = payload.get(key)
            if isinstance(value, dict):
                return value
            if isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict):
                return value[0]
    return payload


def _has_value(row, *keys):
    return any(row.get(key) not in (None, "") for key in keys)


def _valid_status(row):
    for key in ("status", "statusTitle", "instrumentState", "state", "cEtavalTitle", "cEtaval"):
        value = row.get(key)
        if value not in (None, "") and str(value).strip().lower() not in {
            "unknown", "none", "null", "n/a"
        }:
            return True
    return False


# Only codes consistently documented across the TSETMC references are mapped here.
# Ambiguous codes remain NULL until an authoritative source dictionary resolves them.
_TSETMC_YVAL_LABELS = {
    "300": "سهام",
}


def _instrument_type_value(row, type_dictionary):
    for key in ("instrumentType", "type"):
        value = row.get(key)
        if value not in (None, ""):
            return str(value).strip()
    yval = row.get("yVal")
    if yval not in (None, ""):
        code = str(yval).strip()
        return type_dictionary.get(code) or _TSETMC_YVAL_LABELS.get(code)
    return None


def _state_row(payload, instrument_id):
    """Select the state row belonging to this exact instrument from TSETMC's response."""
    value = payload
    if isinstance(value, dict):
        for key in ("instrumentState", "data", "result"):
            nested = value.get(key)
            if isinstance(nested, (dict, list)):
                value = nested
                break
    if isinstance(value, dict):
        observed = value.get("insCode") or value.get("inscode")
        if observed not in (None, "") and str(observed).strip() != str(instrument_id):
            raise ValueError(
                f"GetInstrumentState identity mismatch: expected {instrument_id}, received {observed}"
            )
        return value
    if isinstance(value, list):
        matching = []
        for item in value:
            if not isinstance(item, dict):
                continue
            observed = item.get("insCode") or item.get("inscode")
            if observed in (None, "") or str(observed).strip() == str(instrument_id):
                matching.append(item)
        if not matching:
            return {}
        return max(matching, key=lambda item: str(item.get("dEven", "")))
    return {}


def _validate_source_identity(payload, instrument_id, endpoint):
    if not isinstance(payload, dict):
        return
    observed = payload.get("insCode") or payload.get("inscode")
    # TSETMC sometimes returns "0" as a sentinel for an unavailable insCode.
    # Treat it as missing, never as a valid instrument identifier.
    if observed not in (None, "", 0, "0"):
        if str(observed).strip() != str(instrument_id):
            raise ValueError(
                f"{endpoint} identity mismatch: expected {instrument_id}, received {observed}"
            )


def _identity_matches_instrument_info(identity, info):
    """Corroborate an identity payload whose insCode is the TSETMC zero sentinel."""
    if not isinstance(identity, dict) or not isinstance(info, dict):
        return False
    comparable = ("instrumentID", "cIsin", "lVal18AFC", "lVal30")
    matches = [
        key for key in comparable
        if identity.get(key) not in (None, "")
        and info.get(key) not in (None, "")
        and str(identity.get(key)).strip().upper()
            == str(info.get(key)).strip().upper()
    ]
    # Require two independent stable identifiers to avoid accepting a generic row.
    return len(matches) >= 2


def run(database: Database, service: DataService, provider: TsetmcProvider,
        *, limit: int, delay_seconds: float, apply: bool) -> dict:
    with database.connect() as conn:
        source_rows = conn.execute(
            """SELECT instrument_id,symbol,name,isin,market,instrument_type,status,active,raw_json
               FROM instruments WHERE source_id=? ORDER BY instrument_id""",
            (SOURCE_ID,),
        ).fetchall()

    # Read registry state once so unresolved source fields do not trap every
    # subsequent batch on the same first instruments.
    with database.connect() as conn:
        registry_ids = {
            item["instrument_id"] for item in conn.execute(
                "SELECT instrument_id FROM instrument_identity_registry"
            )
        }
        linked_instrument_ids = {
            item["instrument_id"] for item in conn.execute(
                "SELECT instrument_id FROM instrument_company_links"
            )
        }
        company_names = {
            item["company_id"]: str(item["canonical_name"] or "").strip()
            for item in conn.execute(
                "SELECT company_id,canonical_name FROM company_identity_registry"
            )
        }

    # Include never-enriched rows, incorrect legacy cIsin -> isin mappings,
    # actionable source fields, and missing registry/company relationships.
    targets = []
    for row in source_rows:
        try:
            raw_payload = json.loads(row["raw_json"] or "{}")
        except (TypeError, ValueError):
            raw_payload = {}
        if not isinstance(raw_payload, dict):
            raw_payload = {}
        source_info = raw_payload.get("_behzad_ai_instrument_info")
        if not isinstance(source_info, dict):
            source_info = {}
        source_state = raw_payload.get("_behzad_ai_instrument_state")
        if not isinstance(source_state, dict):
            source_state = {}
        source_instrument_isin = (
            source_info.get("instrumentID") or raw_payload.get("instrumentID")
        )
        source_type_value = _instrument_type_value(source_info or raw_payload, {})
        source_status_value = (
            source_state.get("cEtavalTitle") or source_state.get("cEtaval")
            or source_info.get("status") or source_info.get("statusTitle")
        )
        company_id = str(
            source_info.get("cIsin") or raw_payload.get("cIsin") or ""
        ).strip().upper()
        company_name = str(
            source_info.get("lSoc30") or raw_payload.get("lSoc30") or ""
        ).strip()
        company_conflict = bool(
            company_id and company_name and company_id in company_names
            and company_names[company_id] and company_names[company_id] != company_name
        )
        needs_enrichment = (
            not source_info
            or (
                source_instrument_isin not in (None, "")
                and str(row["isin"] or "").strip().upper()
                    != str(source_instrument_isin).strip().upper()
            )
            or (
                row["instrument_type"] in (None, "")
                and source_type_value is not None
            )
            or (
                (row["status"] is None or str(row["status"]).strip().lower() in ("", "unknown"))
                and source_status_value not in (None, "")
            )
            or row["instrument_id"] not in registry_ids
            or (
                company_id and company_name and not company_conflict
                and row["instrument_id"] not in linked_instrument_ids
            )
        )
        if needs_enrichment:
            targets.append(row)
    targets = targets[:limit]

    type_dictionary = {}
    source_warnings = []
    state_date = datetime.now(timezone.utc).strftime("%Y%m%d")
    try:
        static_rows = provider.static_data()
        if isinstance(static_rows, dict):
            static_rows = static_rows.get("staticData", [])
        if isinstance(static_rows, list):
            for item in static_rows:
                if not isinstance(item, dict):
                    continue
                kind = str(item.get("type", "")).strip().lower()
                code = item.get("code")
                label = item.get("name") or item.get("title")
                if kind == "yval" and code not in (None, "") and label:
                    type_dictionary[str(code).strip()] = str(label).strip()
    except Exception as exc:
        source_warnings.append({"endpoint": "StaticData/GetStaticData", "error": str(exc)[:300]})

    counts = {
        "targeted": len(targets), "fetched": 0, "identity_fetched": 0,
        "info_fetched": 0, "persisted": 0, "not_found": 0,
        "invalid_payload": 0, "errors": 0, "isin_filled": 0,
        "instrument_type_filled": 0, "type_dictionary_entries": len(type_dictionary),
        "type_code_unmapped": 0, "status_filled": 0, "state_fetched": 0,
        "isin_corrected": 0, "isin_cleared_misclassified": 0,
        "registry_instruments": 0,
        "company_rows_registered": 0, "company_links_registered": 0,
        "company_link_conflicts": 0,
    }
    identity_service = InstrumentIdentityService(database.path) if apply else None
    failures = []
    for index, target in enumerate(targets):
        instrument_id = str(target["instrument_id"])
        endpoint_errors = []
        try:
            info = {}
            identity = {}
            try:
                raw_info = provider.instrument_info(instrument_id)
                info = _unwrap(raw_info, "instrumentInfo")
                if isinstance(info, dict) and info:
                    _validate_source_identity(info, instrument_id, "GetInstrumentInfo")
                    counts["info_fetched"] += 1
                else:
                    info = {}
            except Exception as exc:
                endpoint_errors.append({"endpoint": "GetInstrumentInfo", "error": str(exc)[:300]})

            info_has_identity = (
                _has_value(info, "cIsin", "isin", "ISIN")
                and isinstance(info.get("sector"), dict)
                and isinstance(info.get("subSector"), dict)
            )
            if info_has_identity:
                # GetInstrumentInfo already carries ISIN and sector identity;
                # avoid a second endpoint known to return empty/mismatched rows.
                identity = {}
            else:
                try:
                    raw_identity = provider.instrument_identity(instrument_id)
                    identity = _unwrap(raw_identity, "instrumentIdentity")
                    if isinstance(identity, dict) and identity:
                        identity_code = identity.get("insCode") or identity.get("inscode")
                        if str(identity_code or "").strip() == "0":
                            if not _identity_matches_instrument_info(identity, info):
                                raise ValueError(
                                    "GetInstrumentIdentity returned insCode=0 and could not be "
                                    "corroborate its identity against GetInstrumentInfo"
                                )
                        else:
                            _validate_source_identity(identity, instrument_id, "GetInstrumentIdentity")
                        counts["identity_fetched"] += 1
                    else:
                        identity = {}
                except Exception as exc:
                    # This endpoint is documented as intermittently empty.
                    # A valid GetInstrumentInfo response remains independently usable.
                    endpoint_errors.append({"endpoint": "GetInstrumentIdentity", "error": str(exc)[:300]})
                    identity = {}

            state = {}
            try:
                raw_state = provider.instrument_state(instrument_id, state_date)
                state = _state_row(raw_state, instrument_id)
            except (AttributeError, NotImplementedError):
                pass
            except Exception as exc:
                endpoint_errors.append({"endpoint": "GetInstrumentState", "error": str(exc)[:300]})

            # ClosingPriceInfo embeds the current InstrumentState and is a
            # second source-backed route when the date-specific state feed is empty.
            if not state:
                try:
                    quote_payload = provider.quote(instrument_id)
                    if isinstance(quote_payload, dict):
                        quote_code = quote_payload.get("insCode") or quote_payload.get("inscode")
                        quote_code_value = str(quote_code or "").strip()
                        if quote_code_value not in ("", "0") and quote_code_value != instrument_id:
                            raise ValueError(
                                f"GetClosingPriceInfo identity mismatch: expected {instrument_id}, received {quote_code}"
                            )
                        nested_state = quote_payload.get("instrumentState")
                        # A zero outer insCode plus a nested state with no insCode
                        # is an uncorroborated TSETMC placeholder; do not assign it
                        # to this instrument merely because it came from this URL.
                        nested_code = (
                            nested_state.get("insCode") or nested_state.get("inscode")
                            if isinstance(nested_state, dict) else None
                        )
                        quote_is_correlated = (
                            quote_code_value == instrument_id
                            or str(nested_code or "").strip() == instrument_id
                        )
                        if quote_is_correlated and isinstance(nested_state, (dict, list)):
                            state = _state_row(nested_state, instrument_id)
                except (AttributeError, NotImplementedError):
                    pass
                except Exception as exc:
                    endpoint_errors.append({"endpoint": "GetClosingPriceInfo.instrumentState", "error": str(exc)[:300]})
            if state:
                counts["state_fetched"] += 1

            if not info and not identity:
                counts["not_found"] += 1
                if endpoint_errors:
                    counts["errors"] += 1
                    failures.append({"instrument_id": instrument_id, "endpoint_errors": endpoint_errors})
                continue

            counts["fetched"] += 1
            merged = dict(identity)
            merged.update(info)
            merged["_behzad_ai_identity"] = identity
            merged["_behzad_ai_instrument_info"] = info
            merged["_behzad_ai_instrument_state"] = state
            merged["insCode"] = instrument_id
            state_title = state.get("cEtavalTitle") or state.get("statusTitle")
            state_code = state.get("cEtaval")
            if state_code not in (None, ""):
                merged["cEtaval"] = str(state_code).strip()
            if state_title not in (None, ""):
                merged["cEtavalTitle"] = str(state_title).strip()
                merged["status"] = str(state_title).strip()
            elif state_code not in (None, ""):
                merged["status"] = str(state_code).strip()
            if not _has_value(merged, "instrumentType", "type"):
                mapped_type = _instrument_type_value(merged, type_dictionary)
                if mapped_type:
                    merged["instrumentType"] = mapped_type
                elif merged.get("yVal") not in (None, ""):
                    counts["type_code_unmapped"] += 1

            for column, aliases in (
                ("symbol", ("lVal18AFC", "lva", "lVa", "LVA", "symbol", "ticker")),
                ("name", ("lVal30", "lvc", "lVc", "LVC", "name", "companyName")),
                ("isin", ("instrumentID", "isin", "ISIN")),
                ("market", ("flowTitle", "market", "marketName", "marketCode")),
                ("instrument_type", ("instrumentType", "type")),
                ("status", ("status", "statusTitle", "instrumentState", "state", "cEtavalTitle", "cEtaval")),
            ):
                source_has_value = (
                    _valid_status(merged) if column == "status"
                    else _has_value(merged, *aliases)
                )
                target_value = target[column]
                target_is_valid = (
                    target_value not in (None, "") and str(target_value).strip().lower() != "unknown"
                    if column == "status" else target_value not in (None, "")
                )
                if not source_has_value and target_is_valid:
                    merged[aliases[0]] = target_value

            if not _has_value(merged, "lVal18AFC", "lva", "lVa", "LVA", "symbol", "ticker"):
                counts["invalid_payload"] += 1
                failures.append({"instrument_id": instrument_id, "error": "symbol_missing_in_source_and_database"})
                continue

            source_instrument_isin = merged.get("instrumentID") or merged.get("isin") or merged.get("ISIN")
            if apply:
                ok, detail = service._upsert_instrument(merged, SOURCE_ID)
                if not ok:
                    counts["errors"] += 1
                    failures.append({"instrument_id": instrument_id, "error": str(detail)})
                    continue
                counts["persisted"] += 1
                source_company_isin = str(merged.get("cIsin") or "").strip().upper()
                if (
                    not source_instrument_isin and source_company_isin
                    and target["isin"] not in (None, "")
                    and str(target["isin"]).strip().upper() == source_company_isin
                ):
                    # Correct a known legacy field conflation. The cIsin value
                    # remains intact in raw_json and company identity evidence.
                    with database.connect() as conn, conn:
                        cursor = conn.execute(
                            """UPDATE instruments SET isin=NULL
                               WHERE instrument_id=? AND upper(trim(isin))=?""",
                            (instrument_id, source_company_isin),
                        )
                    counts["isin_cleared_misclassified"] += int(cursor.rowcount == 1)
                if identity_service is not None:
                    try:
                        flow = str(merged.get("flow", "")).strip()
                        exchange_code = {
                            "1": "TSE", "2": "IFB", "4": "BASE",
                            "6": "ENERGY", "7": "IME", "18": "FUND",
                            "19": "PROFESSIONAL",
                        }.get(flow)
                        instrument_type = _instrument_type_value(merged, type_dictionary)
                        evidence = {
                            "source_id": SOURCE_ID,
                            "source_endpoint": "Instrument/GetInstrumentInfo",
                            "insCode": instrument_id,
                            "instrumentID": merged.get("instrumentID"),
                            "cIsin": merged.get("cIsin"),
                            "yVal": merged.get("yVal"),
                            "flow": merged.get("flow"),
                            "cgrValCot": merged.get("cgrValCot"),
                            "cSocCSAC": merged.get("cSocCSAC"),
                            "sector": merged.get("sector"),
                            "subSector": merged.get("subSector"),
                            "identity_endpoint": "Instrument/GetInstrumentIdentity",
                        }
                        identity_service.register_instrument(
                            instrument_id,
                            instrument_type=instrument_type,
                            canonical_symbol=merged.get("lVal18AFC") or merged.get("symbol"),
                            canonical_name=merged.get("lVal30") or merged.get("name"),
                            exchange_code=exchange_code,
                            identity_status="provisional",
                            evidence=evidence,
                        )
                        identity_service.add_instrument_alias(
                            instrument_id, "tsetmc_ins_code", instrument_id, evidence
                        )
                        if source_instrument_isin := (
                            merged.get("instrumentID") or merged.get("isin") or merged.get("ISIN")
                        ):
                            identity_service.add_instrument_alias(
                                instrument_id, "tsetmc_isin",
                                str(source_instrument_isin).strip().upper(), evidence
                            )
                        counts["registry_instruments"] += 1

                        company_id = str(merged.get("cIsin") or "").strip().upper()
                        company_name = str(merged.get("lSoc30") or "").strip()
                        if company_id and company_name:
                            with database.connect() as conn:
                                existing_company = conn.execute(
                                    "SELECT canonical_name FROM company_identity_registry WHERE company_id=?",
                                    (company_id,),
                                ).fetchone()
                            existing_name = (
                                str(existing_company["canonical_name"] or "").strip()
                                if existing_company else ""
                            )
                            if existing_name and existing_name != company_name:
                                counts["company_link_conflicts"] += 1
                                failures.append({
                                    "instrument_id": instrument_id,
                                    "company_id": company_id,
                                    "error": "company_identifier_name_conflict",
                                })
                            else:
                                company_evidence = {
                                    "source_id": SOURCE_ID,
                                    "source_endpoint": "Instrument/GetInstrumentInfo",
                                    "company_identifier_field": "cIsin",
                                    "company_name_field": "lSoc30",
                                    "instrument_id": instrument_id,
                                    "cSocCSAC": merged.get("cSocCSAC"),
                                }
                                identity_service.register_company(
                                    company_id, canonical_name=company_name,
                                    identity_status="provisional",
                                    evidence=company_evidence,
                                )
                                counts["company_rows_registered"] += 1
                                identity_service.link_company(
                                    instrument_id, company_id,
                                    relationship_type="issuer",
                                    evidence=company_evidence,
                                )
                                counts["company_links_registered"] += 1
                    except Exception as identity_exc:
                        counts["errors"] += 1
                        failures.append({
                            "instrument_id": instrument_id,
                            "identity_registry_error": str(identity_exc)[:400],
                        })

            counts["isin_filled"] += int(
                target["isin"] in (None, "") and source_instrument_isin not in (None, "")
            )
            counts["isin_corrected"] += int(
                target["isin"] not in (None, "")
                and source_instrument_isin not in (None, "")
                and str(target["isin"]).strip().upper() != str(source_instrument_isin).strip().upper()
            )
            counts["instrument_type_filled"] += int(
                target["instrument_type"] in (None, "")
                and _instrument_type_value(merged, type_dictionary) is not None
            )
            counts["status_filled"] += int(
                target["status"] in (None, "", "unknown") and _valid_status(merged)
            )
            if endpoint_errors:
                failures.append({"instrument_id": instrument_id, "endpoint_warnings": endpoint_errors})
        except Exception as exc:
            counts["errors"] += 1
            failures.append({"instrument_id": instrument_id, "error": str(exc)[:500]})
        if (index + 1) % 100 == 0 or index + 1 == len(targets):
            print(
                f"[DB-02] processed={index + 1}/{len(targets)} "
                f"fetched={counts['fetched']} persisted={counts['persisted']} "
                f"errors={counts['errors']}",
                file=sys.stderr,
                flush=True,
            )
        if delay_seconds and index + 1 < len(targets):
            time.sleep(delay_seconds)

    coverage_after = identity_coverage(database)
    required_gaps = (
        "missing_symbol", "missing_company_name", "missing_isin",
        "missing_instrument_type", "unknown_activity_status",
    )
    source_coverage_complete = (
        coverage_after["target_instruments"] > 0
        and all(coverage_after.get(key, 0) == 0 for key in required_gaps)
        and coverage_after["registry_rows"] == coverage_after["target_instruments"]
        and coverage_after["ambiguous_symbol_values"] == 0
        and coverage_after["ambiguous_isin_values"] == 0
    )
    if not source_coverage_complete:
        acceptance = "AWAITING_SOURCE"
    elif coverage_after["registry_unverified_rows"]:
        acceptance = "SOURCE_ENRICHMENT_COMPLETE_PENDING_INDEPENDENT_VERIFICATION"
    else:
        acceptance = "PASS_DB02_FULL_ACCEPTANCE"

    return {
        "package": "DB-02_TSETMC_IDENTITY_ENRICHMENT",
        "source_id": SOURCE_ID,
        "mode": "apply" if apply else "dry_run",
        "counts": counts,
        "coverage_after": coverage_after,
        "source_warnings": source_warnings,
        "failures": failures,
        "synthetic_data_used": False,
        "unresolved_fields_remain_null": True,
        "acceptance": acceptance,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--delay-seconds", type=float, default=0.5)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--database", type=Path)
    args = parser.parse_args()
    if args.limit <= 0 or args.delay_seconds < 0:
        parser.error("--limit must be positive and --delay-seconds cannot be negative")

    settings = load_settings()
    db_path = (args.database or settings.database_path).expanduser().resolve()
    if not db_path.is_file():
        parser.error(f"Existing central SQLite database not found: {db_path}")
    database = Database(db_path, settings.busy_timeout_ms)
    if args.apply:
        backup_dir = (
            settings.project_root / "PROJECT_CONTROL" / "backups"
            / ("DB02_TSETMC_IDENTITY_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        )
        backup = database.backup(backup_dir)
        if not Path(backup).is_file():
            raise RuntimeError("Pre-enrichment SQLite backup was not created")
    service = DataService(db=database)
    result = run(
        database, service, service.tsetmc,
        limit=args.limit, delay_seconds=args.delay_seconds, apply=args.apply,
    )
    if args.apply:
        result["backup_path"] = str(backup)
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
    return 0 if result["counts"]["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
