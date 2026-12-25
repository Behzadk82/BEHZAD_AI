"""Central database persistence for phases 10-12."""

import hashlib
import json
import uuid

from datetime import datetime, timezone
from contextlib import closing

from src.core.database import Database
from src.core.config import load_settings


class MarketIntelligenceService:

    def __init__(self, db=None):
        self.settings = None

        if db is None:
            self.settings = load_settings()
            db = Database(
                self.settings.database_path,
                self.settings.busy_timeout_ms
            )

        self.db = db

    def initialize(self):
        settings = self.settings or load_settings()

        return self.db.initialize(
            settings.project_root / "database" / "schema"
        )

    def save(self, domain, subject_key, artifact_type, payload):
        if domain not in {"microstructure", "industry", "event"}:
            raise ValueError("invalid domain")

        if not subject_key or not artifact_type:
            raise ValueError("subject_key and artifact_type required")

        raw = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False
        )

        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()

        with closing(self.db.connect()) as conn:
            conn.execute(
                """INSERT INTO market_intelligence_artifacts
                (artifact_id,domain,subject_key,artifact_type,
                 data_hash,payload_json,created_at)
                VALUES(?,?,?,?,?,?,?)
                ON CONFLICT(domain,subject_key,artifact_type,data_hash)
                DO NOTHING""",
                (
                    str(uuid.uuid4()),
                    domain,
                    str(subject_key),
                    str(artifact_type),
                    digest,
                    raw,
                    datetime.now(timezone.utc).isoformat()
                )
            )
            conn.commit()

        return {
            "domain": domain,
            "subject_key": str(subject_key),
            "artifact_type": str(artifact_type),
            "data_hash": digest
        }

    def history(self, domain, subject_key, limit=50):
        if domain not in {"microstructure", "industry", "event"}:
            raise ValueError("invalid domain")

        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 500:
            raise ValueError("limit must be an integer from 1..500")

        rows = self.db.execute_readonly(
            """SELECT artifact_id,domain,subject_key,artifact_type,
            data_hash,payload_json,created_at
            FROM market_intelligence_artifacts
            WHERE domain=? AND subject_key=?
            ORDER BY created_at DESC LIMIT ?""",
            (domain, str(subject_key), int(limit))
        )

        for row in rows:
            row["payload"] = json.loads(row.pop("payload_json"))

        return rows


    @staticmethod
    def _canonical_json(value):
        return json.dumps(value, ensure_ascii=False, sort_keys=True,
                          separators=(",", ":"), allow_nan=False)

    @staticmethod
    def _required_text(value, field):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field} is required")
        return value.strip()

    @staticmethod
    def _timestamp(value, field):
        from datetime import datetime
        if not isinstance(value, str):
            raise ValueError(f"{field} must be an ISO timestamp")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"invalid {field}") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError(f"{field} must include a timezone")
        return parsed.astimezone(timezone.utc).isoformat()

    def save_order_book_snapshot(self, instrument_id, source_id, observed_at,
                                 bids, asks, provenance):
        """Persist a validated, source-attributed order-book snapshot."""
        from src.market_intelligence.microstructure import validate_order_book
        instrument_id = self._required_text(instrument_id, "instrument_id")
        source_id = self._required_text(source_id, "source_id")
        observed_at = self._timestamp(observed_at, "observed_at")
        if not isinstance(provenance, dict) or not provenance:
            raise ValueError("provenance metadata is required")
        book = validate_order_book(bids, asks)
        bids_json = self._canonical_json(book["bids"])
        asks_json = self._canonical_json(book["asks"])
        provenance_json = self._canonical_json(provenance)
        validation_json = self._canonical_json({"valid": True, "level_count": {
            "bids": len(book["bids"]), "asks": len(book["asks"])
        }})
        raw = self._canonical_json({"bids": book["bids"], "asks": book["asks"]})
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        snapshot_id = str(uuid.uuid4())
        received_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn:
            conn.execute("""INSERT INTO microstructure_order_book_snapshots
                (snapshot_id,instrument_id,source_id,observed_at,received_at,
                 bids_json,asks_json,validation_json,provenance_json,data_hash)
                VALUES(?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(instrument_id,source_id,observed_at,data_hash) DO NOTHING""",
                (snapshot_id,instrument_id,source_id,observed_at,received_at,
                 bids_json,asks_json,validation_json,provenance_json,digest))
            conn.commit()
            row = conn.execute("""SELECT snapshot_id FROM microstructure_order_book_snapshots
                WHERE instrument_id=? AND source_id=? AND observed_at=? AND data_hash=?""",
                (instrument_id,source_id,observed_at,digest)).fetchone()
        return {"snapshot_id": row[0], "data_hash": digest, "inserted_or_existing": True}

    def save_trade_batch(self, instrument_id, source_id, window_start, window_end,
                         trades, provenance):
        """Persist timestamped trades without fabricating aggressor-side labels."""
        from math import isfinite
        instrument_id = self._required_text(instrument_id, "instrument_id")
        source_id = self._required_text(source_id, "source_id")
        start = self._timestamp(window_start, "window_start")
        end = self._timestamp(window_end, "window_end")
        if end <= start:
            raise ValueError("window_end must be after window_start")
        if not isinstance(trades, list) or not trades:
            raise ValueError("non-empty trades list required")
        if not isinstance(provenance, dict) or not provenance:
            raise ValueError("provenance metadata is required")
        normalized = []
        for item in trades:
            if not isinstance(item, dict):
                raise ValueError("each trade must be an object")
            if isinstance(item.get("price"), bool) or isinstance(item.get("quantity"), bool):
                raise ValueError("boolean trade price or quantity is not allowed")
            price, quantity = float(item["price"]), float(item["quantity"])
            if not isfinite(price) or price <= 0 or not isfinite(quantity) or quantity < 0:
                raise ValueError("invalid trade price or quantity")
            stamp = self._timestamp(item.get("timestamp"), "trade timestamp")
            if stamp < start or stamp > end:
                raise ValueError("trade timestamp outside declared window")
            row = {"timestamp": stamp, "price": price, "quantity": quantity}
            if item.get("side") is not None:
                side = str(item["side"]).lower()
                if side not in {"buy", "sell", "b", "s", "buyer_initiated", "seller_initiated", "unknown"}:
                    raise ValueError("unsupported aggressor side")
                row["side"] = side
            normalized.append(row)
        normalized.sort(key=lambda x: x["timestamp"])
        trades_json = self._canonical_json(normalized)
        provenance_json = self._canonical_json(provenance)
        digest = hashlib.sha256(trades_json.encode("utf-8")).hexdigest()
        batch_id = str(uuid.uuid4())
        received_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn:
            conn.execute("""INSERT INTO microstructure_trade_batches
                (batch_id,instrument_id,source_id,window_start,window_end,received_at,
                 trades_json,provenance_json,data_hash)
                VALUES(?,?,?,?,?,?,?,?,?)
                ON CONFLICT(instrument_id,source_id,window_start,window_end,data_hash) DO NOTHING""",
                (batch_id,instrument_id,source_id,start,end,received_at,
                 trades_json,provenance_json,digest))
            conn.commit()
            row = conn.execute("""SELECT batch_id FROM microstructure_trade_batches
                WHERE instrument_id=? AND source_id=? AND window_start=? AND window_end=? AND data_hash=?""",
                (instrument_id,source_id,start,end,digest)).fetchone()
        return {"batch_id": row[0], "data_hash": digest}

    def save_microstructure_calculation(self, instrument_id, calculation_type,
                                        result, parameters, provenance,
                                        snapshot_id=None, trade_batch_id=None):
        instrument_id = self._required_text(instrument_id, "instrument_id")
        calculation_type = self._required_text(calculation_type, "calculation_type")
        if not isinstance(result, dict) or not isinstance(parameters, dict):
            raise ValueError("result and parameters must be objects")
        if not isinstance(provenance, dict) or not provenance:
            raise ValueError("provenance metadata is required")
        if not snapshot_id and not trade_batch_id:
            raise ValueError("at least one persisted input reference is required")
        result_json = self._canonical_json(result)
        parameters_json = self._canonical_json(parameters)
        provenance_json = self._canonical_json(provenance)
        digest = hashlib.sha256(result_json.encode("utf-8")).hexdigest()
        run_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn:
            conn.execute("""INSERT INTO microstructure_calculation_runs
                (run_id,instrument_id,calculation_type,input_snapshot_id,input_trade_batch_id,
                 parameters_json,result_json,provenance_json,created_at,result_hash)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (run_id,instrument_id,calculation_type,snapshot_id,trade_batch_id,
                 parameters_json,result_json,provenance_json,created_at,digest))
            conn.commit()
        return {"run_id": run_id, "result_hash": digest, "created_at": created_at}

    def save_industry_observation(self, observation):
        """Persist validated company/industry data with source and evidence lineage."""
        from src.market_intelligence.industry import validate_company_observation
        item = validate_company_observation(observation)
        metrics_json = self._canonical_json(item["metrics"])
        evidence_json = self._canonical_json(item["evidence"])
        payload = self._canonical_json(item)
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        observation_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn:
            conn.execute("""INSERT INTO industry_company_observations
                (observation_id,entity_id,entity_type,period,source_id,unit,currency,
                 frequency,quality_status,metrics_json,evidence_json,payload_hash,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(entity_id,entity_type,period,source_id,payload_hash) DO NOTHING""",
                (observation_id,item["entity_id"],item["entity_type"],item["period"],
                 item["source_id"],item["unit"],item["currency"],item["frequency"],
                 item["quality_status"],metrics_json,evidence_json,digest,created_at))
            conn.commit()
            row = conn.execute("""SELECT observation_id FROM industry_company_observations
                WHERE entity_id=? AND entity_type=? AND period=? AND source_id=? AND payload_hash=?""",
                (item["entity_id"],item["entity_type"],item["period"],item["source_id"],digest)).fetchone()
        return {"observation_id": row[0], "payload_hash": digest, "entity_id": item["entity_id"]}

    def save_industry_analysis(self, subject_entity_id, analysis_type, as_of,
                               input_observation_ids, parameters, result, evidence):
        """Persist a reproducible analysis linked to previously stored observations."""
        subject_entity_id = self._required_text(subject_entity_id, "subject_entity_id")
        analysis_type = self._required_text(analysis_type, "analysis_type")
        as_of = self._timestamp(as_of, "as_of")
        if not isinstance(input_observation_ids, list) or not input_observation_ids:
            raise ValueError("input_observation_ids must be non-empty")
        if len(set(input_observation_ids)) != len(input_observation_ids):
            raise ValueError("duplicate input observation IDs")
        if not isinstance(parameters, dict) or not isinstance(result, dict):
            raise ValueError("parameters and result must be objects")
        if not isinstance(evidence, list) or not evidence:
            raise ValueError("analysis evidence is required")
        from src.market_intelligence.industry import validate_evidence_record
        normalized_evidence = [validate_evidence_record(x) for x in evidence]
        parameters_json = self._canonical_json(parameters)
        result_json = self._canonical_json(result)
        evidence_json = self._canonical_json(normalized_evidence)
        inputs_json = self._canonical_json(input_observation_ids)
        digest = hashlib.sha256(result_json.encode("utf-8")).hexdigest()
        analysis_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with closing(self.db.connect()) as conn:
            placeholders = ",".join("?" for _ in input_observation_ids)
            rows = conn.execute(f"SELECT observation_id,entity_id FROM industry_company_observations WHERE observation_id IN ({placeholders})", tuple(input_observation_ids)).fetchall()
            if len(rows) != len(input_observation_ids):
                raise ValueError("one or more input observations do not exist")
            if subject_entity_id not in {row["entity_id"] for row in rows}:
                raise ValueError("input observations do not include the subject entity")
            conn.execute("""INSERT INTO industry_analysis_runs
                (analysis_id,subject_entity_id,analysis_type,as_of,input_observation_ids_json,
                 parameters_json,result_json,evidence_json,result_hash,created_at)
                VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (analysis_id,subject_entity_id,analysis_type,as_of,inputs_json,
                 parameters_json,result_json,evidence_json,digest,created_at))
            conn.commit()
        return {"analysis_id": analysis_id, "result_hash": digest, "created_at": created_at}

    def industry_observation_history(self, entity_id, limit=100):
        entity_id = self._required_text(entity_id, "entity_id")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer from 1..1000")
        rows = self.db.execute_readonly("""SELECT * FROM industry_company_observations
            WHERE entity_id=? ORDER BY period DESC,created_at DESC LIMIT ?""",
            (entity_id, int(limit)))
        for row in rows:
            row["metrics"] = json.loads(row.pop("metrics_json"))
            row["evidence"] = json.loads(row.pop("evidence_json"))
        return rows
