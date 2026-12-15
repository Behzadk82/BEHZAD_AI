#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import json
import math
import sqlite3
from datetime import datetime
from collections import Counter, defaultdict

DB = "database/behzad_ai.sqlite3"
BATCH = 3
OUT = "PROJECT_CONTROL/DB_AUDITS"

def num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except Exception:
        return None

def sample(store, group, key, item, limit=5):
    if len(store[group][key]) < limit:
        store[group][key].append(item)

def root_symbol(s):
    return re.sub(r"\d+$", "", str(s or ""))

def main():
    if not os.path.isfile(DB):
        raise SystemExit("DATABASE_NOT_FOUND: " + DB)

    os.makedirs(OUT, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row

    integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
    fk = con.execute("PRAGMA foreign_key_check").fetchall()

    if integrity != "ok":
        raise SystemExit("DATABASE_INTEGRITY_FAILED: " + integrity)

    rows = con.execute("""
        SELECT m.record_id, m.instrument_id, m.symbol,
               m.raw_json, m.normalized_json,
               i.instrument_type, i.market
        FROM market_data_records m
        LEFT JOIN instruments i
          ON i.instrument_id = m.instrument_id
        WHERE m.batch_id = ?
        ORDER BY m.symbol
    """, (BATCH,)).fetchall()

    if not rows:
        raise SystemExit("NO_RECORDS_FOR_BATCH_" + str(BATCH))

    stats = Counter()
    by_type = defaultdict(Counter)
    by_root = defaultdict(Counter)

    # Correct nested dictionaries
    ratios = defaultdict(Counter)
    ratio_samples = defaultdict(lambda: defaultdict(list))
    anomalies = defaultdict(lambda: defaultdict(list))

    raw_types = defaultdict(Counter)
    normalized_types = defaultdict(Counter)
    missing = Counter()

    required = (
        "pcl", "pdv", "pf", "py", "pmn", "pmx",
        "pc", "pcpc", "qtc", "qtj", "ztt"
    )

    factor_candidates = (1, 10, 100, 1000, 1675, 10000)

    for r in rows:
        symbol = r["symbol"] or ""
        typ = r["instrument_type"] or "UNKNOWN"
        root = root_symbol(symbol)

        try:
            raw = json.loads(r["raw_json"] or "{}")
            if not isinstance(raw, dict):
                raw = {}
                stats["INVALID_RAW_OBJECT"] += 1
        except Exception:
            raw = {}
            stats["INVALID_RAW_JSON"] += 1

        try:
            norm = json.loads(r["normalized_json"] or "{}")
            if not isinstance(norm, dict):
                norm = {}
        except Exception:
            norm = {}

        for k, v in raw.items():
            raw_types[k][type(v).__name__] += 1

        for k, v in norm.items():
            normalized_types[k][type(v).__name__] += 1

        for k in required:
            if k not in raw:
                missing[k] += 1

        v = {k: num(raw.get(k)) for k in required}
        pcl, pdv, pf = v["pcl"], v["pdv"], v["pf"]
        py, pmn, pmx = v["py"], v["pmn"], v["pmx"]
        pc, pcpc = v["pc"], v["pcpc"]
        qtc, qtj, ztt = v["qtc"], v["qtj"], v["ztt"]

        stats["RECORDS"] += 1
        by_type[typ]["RECORDS"] += 1
        by_root[root]["RECORDS"] += 1

        # Closing price change relation
        if None not in (pcl, py, pcpc):
            passed = abs((pcl - py) - pcpc) <= 1
            key = "PCPC_RELATION_" + ("PASS" if passed else "FAIL")
            stats[key] += 1
            by_type[typ][key] += 1
            if not passed:
                sample(anomalies, key, typ, {
                    "symbol": symbol, "pcl": pcl,
                    "py": py, "pcpc": pcpc
                })

        # Last price change relation
        if None not in (pdv, py, pc):
            passed = abs((pdv - py) - pc) <= 1
            key = "PC_RELATION_" + ("PASS" if passed else "FAIL")
            stats[key] += 1
            by_type[typ][key] += 1
            if not passed:
                sample(anomalies, key, typ, {
                    "symbol": symbol, "pdv": pdv,
                    "py": py, "pc": pc,
                    "calculated": pdv - py
                })

        # Daily price range
        if None not in (pcl, pmn, pmx) and pmn > 0 and pmx > 0:
            passed = pmn <= pcl <= pmx
            key = "CLOSE_RANGE_" + ("PASS" if passed else "FAIL")
            stats[key] += 1
            by_type[typ][key] += 1
            if not passed:
                sample(anomalies, key, typ, {
                    "symbol": symbol, "pcl": pcl,
                    "pmn": pmn, "pmx": pmx
                })

        if None not in (pf, pmn, pmx) and pf > 0 and pmn > 0 and pmx > 0:
            passed = pmn <= pf <= pmx
            key = "OPEN_RANGE_" + ("PASS" if passed else "FAIL")
            stats[key] += 1
            by_type[typ][key] += 1

        # Trading activity
        if None not in (qtj, qtc, ztt):
            if qtj == 0 and qtc == 0 and ztt == 0:
                key = "NO_TRADE_ALL_ZERO"
            elif qtj > 0 and qtc > 0 and ztt > 0:
                key = "TRADED_ALL_POSITIVE"
            else:
                key = "TRADE_FIELDS_INCONSISTENT"
                sample(anomalies, key, typ, {
                    "symbol": symbol, "qtj": qtj,
                    "qtc": qtc, "ztt": ztt
                })
            stats[key] += 1
            by_type[typ][key] += 1

        # Value / price / volume ratio
        if None not in (pcl, qtj, qtc) and pcl > 0 and qtj > 0 and qtc > 0:
            ratio = qtc / (pcl * qtj)
            nearest = min(
                factor_candidates,
                key=lambda f: abs(ratio - f) / f
            )
            distance = abs(ratio - nearest) / nearest
            label = str(nearest) if distance <= 0.05 else "OTHER"

            stats["VALUE_RATIO_TESTED"] += 1
            by_type[typ]["VALUE_RATIO_TESTED"] += 1
            by_root[root]["VALUE_RATIO_TESTED"] += 1

            ratios[typ][label] += 1
            ratios["ROOT:" + root][label] += 1

            sample(ratio_samples, typ, label, {
                "symbol": symbol,
                "ratio": round(ratio, 6),
                "nearest_factor": nearest,
                "relative_distance": round(distance, 6),
                "pcl": pcl, "qtj": qtj, "qtc": qtc
            })

            if abs(ratio - 1) <= 0.02:
                stats["VALUE_RATIO_NEAR_1"] += 1
                by_type[typ]["VALUE_RATIO_NEAR_1"] += 1
            else:
                stats["VALUE_RATIO_NOT_NEAR_1"] += 1
                by_type[typ]["VALUE_RATIO_NOT_NEAR_1"] += 1

        # Existing normalized field validation
        comparisons = {
            "closing_price": pcl,
            "last_price": pdv,
            "high_price": pmx,
            "low_price": pmn,
            "volume": qtj,
            "value": qtc,
            "trade_count": ztt,
            "previous_close": py
        }

        for key, expected in comparisons.items():
            actual = num(norm.get(key))
            if actual is None or expected is None:
                stats["NORMALIZED_" + key.upper() + "_UNTESTABLE"] += 1
            elif abs(actual - expected) <= max(1, abs(expected) * 1e-9):
                stats["NORMALIZED_" + key.upper() + "_PASS"] += 1
            else:
                stats["NORMALIZED_" + key.upper() + "_FAIL"] += 1
                sample(anomalies, "NORMALIZED_MISMATCH", key, {
                    "symbol": symbol,
                    "normalized": actual,
                    "raw_expected": expected
                })

    ratio_report = {}
    all_groups = set(ratios) | set(ratio_samples)
    for group in sorted(all_groups):
        ratio_report[group] = {
            "counts": dict(ratios[group]),
            "samples": {
                label: items
                for label, items in ratio_samples[group].items()
            }
        }

    report = {
        "package": "DB-04S",
        "mode": "read_only",
        "batch_id": BATCH,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "records": len(rows),
        "global_statistics": dict(stats),
        "statistics_by_instrument_type": {
            k: dict(v) for k, v in by_type.items()
        },
        "statistics_by_symbol_root_top100": {
            k: dict(v) for k, v in sorted(
                by_root.items(),
                key=lambda x: x[1]["RECORDS"],
                reverse=True
            )[:100]
        },
        "value_ratio_factor_analysis": ratio_report,
        "anomaly_samples": {
            group: dict(groups)
            for group, groups in anomalies.items()
        },
        "raw_field_types": {
            k: dict(v) for k, v in raw_types.items()
        },
        "normalized_field_types": {
            k: dict(v) for k, v in normalized_types.items()
        },
        "missing_required_raw_fields": dict(missing),
        "integrity_check": integrity,
        "foreign_key_violation_count": len(fk),
        "database_changed": False
    }

    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    path = os.path.join(OUT, "DB04S_" + stamp + ".json")

    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("\nREPORT:", path)
    print("INTEGRITY:", integrity)
    print("FOREIGN_KEY_VIOLATIONS:", len(fk))
    print("DATABASE_CHANGED: False")

    con.close()

if __name__ == "__main__":
    main()
