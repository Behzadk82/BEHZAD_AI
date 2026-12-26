from __future__ import annotations

import json
import math
import uuid
from datetime import datetime, timezone
from contextlib import closing

from . import registry
from .mother_catalog import register_mother_catalog
from src.core.database import Database
from src.core.config import load_settings


def _now():
    return datetime.now(timezone.utc).isoformat()


def _json(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


class AdvancedIndicatorService:
    def __init__(self, db=None):
        if db is not None:
            self.db = db
        else:
            settings = load_settings()
            self.db = Database(
                settings.database_path,
                settings.busy_timeout_ms,
            )

    def initialize(self):
        settings = load_settings()
        return self.db.initialize(
            settings.project_root / "database" / "schema"
        )

    def register_catalog(self):
        rows = []
        for item in registry.CATALOG:
            params = item["parameters"]
            rows.append((
                item["indicator_id"],
                item["name"],
                item["category"],
                _json(item["inputs"].split(",")),
                _json([] if params == "none" else params.split(",")),
                item["description"],
                "1.0.0",
                _now(),
            ))

        with closing(self.db.connect()) as conn, conn:
            conn.executemany(
                """
                INSERT INTO indicator_definitions(
                    indicator_id, name, category, inputs_json,
                    parameters_json, description, version, updated_at
                )
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(indicator_id) DO UPDATE SET
                    name=excluded.name,
                    category=excluded.category,
                    inputs_json=excluded.inputs_json,
                    parameters_json=excluded.parameters_json,
                    description=excluded.description,
                    version=excluded.version,
                    updated_at=excluded.updated_at
                """,
                rows,
            )
        with closing(self.db.connect()) as conn, conn:
            register_mother_catalog(conn, registry.CATALOG)
        return len(rows)

    def calculate(
        self,
        name,
        inputs,
        params=None,
        instrument_id=None,
        timeframe="1d",
        persist=True,
    ):
        key = str(name).upper()
        if not isinstance(inputs, dict):
            raise ValueError("inputs must be a mapping")
        if params is not None and not isinstance(params, dict):
            raise ValueError("params must be a mapping")
        params = dict(params or {})
        if not isinstance(timeframe, str) or not timeframe.strip():
            raise ValueError("timeframe must be a non-empty string")
        timeframe = timeframe.strip()

        if key not in registry.FUNCTIONS:
            raise ValueError(f"Unknown indicator: {name}")

        if key not in registry.INDICATORS:
            raise ValueError(f"Indicator metadata missing: {key}")

        result = registry.FUNCTIONS[key](**inputs, **params)
        payload = result if isinstance(result, dict) else {"value": result}

        if not isinstance(payload, dict) or not payload:
            raise ValueError("Indicator must return a non-empty series or series dictionary")

        normalized = {}
        expected_length = None

        for output_name, values in payload.items():
            if not isinstance(output_name, str) or not output_name:
                raise ValueError("Output names must be non-empty strings")
            if not isinstance(values, (list, tuple)):
                raise ValueError(
                    f"Indicator output '{output_name}' must be a list or tuple"
                )

            values = list(values)
            if expected_length is None:
                expected_length = len(values)
            elif len(values) != expected_length:
                raise ValueError("All named output series must have equal lengths")

            for index, value in enumerate(values):
                if value is None:
                    continue
                if isinstance(value, bool):
                    raise ValueError(f"Boolean value in numeric output '{output_name}'")
                try:
                    number = float(value)
                except (TypeError, ValueError, OverflowError) as exc:
                    raise ValueError(f"Non-numeric value in output '{output_name}'") from exc
                if not math.isfinite(number):
                    raise ValueError(f"Non-finite value in output '{output_name}'")
                values[index] = number

            normalized[output_name] = values

        if persist:
            if not instrument_id:
                raise ValueError(
                    "instrument_id is required when persist=True"
                )

            params_json = _json(params)
            now = _now()
            indicator_id = "IND-" + key

            with closing(self.db.connect()) as conn, conn:
                exists = conn.execute(
                    "SELECT 1 FROM instruments WHERE instrument_id=?",
                    (str(instrument_id),),
                ).fetchone()

                if not exists:
                    raise ValueError(
                        "instrument_id does not exist in central instruments table"
                    )

                # Every output is stored independently in the new table.
                for output_name, values in normalized.items():
                    for index, value in enumerate(values):
                        if value is None:
                            continue

                        conn.execute(
                            """
                            INSERT INTO indicator_value_outputs(
                                output_value_id, indicator_id, instrument_id,
                                timeframe, output_name, point_index, value,
                                parameters_json, calculated_at
                            )
                            VALUES(?,?,?,?,?,?,?,?,?)
                            ON CONFLICT(
                                indicator_id, instrument_id, timeframe,
                                output_name, point_index, parameters_json
                            )
                            DO UPDATE SET
                                value=excluded.value,
                                calculated_at=excluded.calculated_at
                            """,
                            (
                                str(uuid.uuid4()),
                                indicator_id,
                                str(instrument_id),
                                timeframe,
                                output_name,
                                index,
                                float(value),
                                params_json,
                                now,
                            ),
                        )

                # Backward compatibility: preserve the old table for
                # single-output indicators only. Multi-output data must
                # never collide in the old table.
                if len(normalized) == 1:
                    output_name, values = next(iter(normalized.items()))
                    for index, value in enumerate(values):
                        if value is None:
                            continue

                        conn.execute(
                            """
                            INSERT INTO indicator_values(
                                value_id, indicator_id, instrument_id,
                                timeframe, point_index, value,
                                parameters_json, calculated_at
                            )
                            VALUES(?,?,?,?,?,?,?,?)
                            ON CONFLICT(
                                indicator_id, instrument_id, timeframe,
                                point_index, parameters_json
                            )
                            DO UPDATE SET
                                value=excluded.value,
                                calculated_at=excluded.calculated_at
                            """,
                            (
                                str(uuid.uuid4()),
                                indicator_id,
                                str(instrument_id),
                                timeframe,
                                index,
                                float(value),
                                params_json,
                                now,
                            ),
                        )

        return {
            "indicator_id": "IND-" + key,
            "category": registry.INDICATORS[key][0],
            "parameters": params,
            "outputs": normalized,
            "persisted": bool(persist),
            "trading_signal": False,
        }
