#!/usr/bin/env python3
"""CODE134-CODE143: Stage 02 ten-action integration and acceptance package."""
from __future__ import annotations
import ast
import hashlib
import importlib
import inspect
import json
import os
import shutil
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "indicators"
TARGETS = {
    "registry": SRC / "registry.py",
    "catalog": SRC / "mother_catalog.py",
    "execution": SRC / "mother_execution.py",
}
STAMP = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
BACKUP_DIR = ROOT / "database" / "backups" / f"pre_code134_{STAMP}"
REPORT_DIR = ROOT / "reports"
REPORT_JSON = REPORT_DIR / f"STAGE02_BATCH10_CODE134_{STAMP}.json"
REPORT_TXT = REPORT_DIR / f"STAGE02_BATCH10_CODE134_{STAMP}.txt"
MARKER = "BEHZAD_CODE134_STAGE02_BATCH10_V1"

EXPECTED_IRAN_KEYS = {
    "IRAN_RETAIL_INSTITUTIONAL_BUYING_POWER",
    "IRAN_RETAIL_INSTITUTIONAL_SELLING_POWER",
    "IRAN_RETAIL_AVERAGE_BUY_VALUE",
    "IRAN_RETAIL_AVERAGE_SELL_VALUE",
    "IRAN_BUYER_SELLER_COUNT_RATIO",
    "IRAN_RETAIL_BUY_SELL_VOLUME_RATIO",
    "IRAN_RETAIL_MONEY_INFLOW",
    "IRAN_RETAIL_MONEY_OUTFLOW",
    "IRAN_RETAIL_NET_CASH_FLOW",
    "IRAN_SMALL_TRADE_TURNOVER_VALUE",
    "IRAN_TURNOVER_TO_MARKET_CAP_RATIO",
    "IRAN_SUSPICIOUS_VOLUME_FLAG",
    "IRAN_VOLUME_TO_MONTHLY_AVERAGE_RATIO",
    "IRAN_ACTIVE_BUYER_CODE_COUNT",
    "IRAN_ACTIVE_SELLER_CODE_COUNT",
    "IRAN_BUY_SELL_QUEUE_STATE",
    "IRAN_BUY_SELL_ORDER_VOLUME_RATIO",
    "IRAN_RETAIL_INSTITUTIONAL_OWNERSHIP_CHANGE",
    "IRAN_ORDER_POWER_RATIO",
    "IRAN_BLOCK_TRADE_VALUE",
    "IRAN_FREE_FLOAT_CHANGE",
    "IRAN_VOLUME_TO_FREE_FLOAT_RATIO",
    "IRAN_DIVIDEND_ADJUSTED_RETURN",
    "IRAN_EQUAL_WEIGHT_INDEX_RETURN",
    "IRAN_SYMBOL_INDEX_CORRELATION",
}


def write_report(report):
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [f"{k}: {v}" for k, v in report.items() if not isinstance(v, (dict, list))]
    lines += ["", "DETAILS:", json.dumps(report, ensure_ascii=False, indent=2)]
    REPORT_TXT.write_text("\n".join(lines), encoding="utf-8")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def patch_file(path, transform, key):
    original = path.read_text(encoding="utf-8")
    updated, details = transform(original)
    if updated != original:
        path.write_text(updated, encoding="utf-8")
    return {"changed": updated != original, **details}


def patch_catalog(text):
    wrong = '"همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_ROLLING_CORRELATION"'
    right = '"همبستگی_نماد_با_شاخص_کل": "IRAN_SYMBOL_INDEX_CORRELATION"'
    count = text.count(wrong)
    if count == 0 and right in text:
        return text, {"alias_repaired": False, "reason": "already_correct"}
    if count != 1:
        raise RuntimeError(f"Expected exactly one stale Batch-5 alias; found {count}")
    return text.replace(wrong, right, 1), {"alias_repaired": True}


def patch_registry(text):
    # The CODE105 overlay is optional; the uploaded Batch-5 module is the canonical fallback.
    optional_block = (
        "# BEHZAD_CODE105_FIX1_STAGE02_IRAN_BATCH5_REGISTRY_V1\n"
        "from . import stage02_iran_batch5_code105 as _stage02_iran_batch5_code105\n"
        "INDICATORS.update(_stage02_iran_batch5_code105.INDICATORS)\n"
        "FUNCTIONS.update(_stage02_iran_batch5_code105.FUNCTIONS)\n"
    )
    overlay = SRC / "stage02_iran_batch5_code105.py"
    overlay_removed = False
    if not overlay.exists() and optional_block in text:
        text = text.replace(optional_block, "", 1)
        overlay_removed = True
    if "from . import orderflow as _stage02_orderflow" not in text:
        anchor = "MISSING_FUNCTIONS = sorted(set(INDICATORS) - set(FUNCTIONS))"
        if text.count(anchor) != 1:
            raise RuntimeError("Registry insertion anchor missing or ambiguous")
        block = (
            "# BEHZAD_CODE134_STAGE02_ORDERFLOW_REGISTRY_V1\n"
            "from . import orderflow as _stage02_orderflow\n"
            "_orderflow_key_collisions = set(INDICATORS).intersection(_stage02_orderflow.INDICATORS)\n"
            "if _orderflow_key_collisions:\n"
            "    raise RuntimeError(f'Order-flow registry key collision: {sorted(_orderflow_key_collisions)}')\n"
            "INDICATORS.update(_stage02_orderflow.INDICATORS)\n"
            "FUNCTIONS.update(_stage02_orderflow.FUNCTIONS)\n\n"
        )
        text = text.replace(anchor, block + anchor, 1)
    return text, {"orderflow_registered": "from . import orderflow as _stage02_orderflow" in text,
                  "missing_optional_code105_overlay_removed": overlay_removed}


def patch_execution(text):
    if MARKER in text:
        return text, {"iran_dispatch_added": False, "orderbook_dispatch_repaired": False,
                      "reason": "already_patched"}

    start = text.find("    # CODE 70: ORDER BOOK SERIES ADAPTER")
    end_token = '    close=_series(data.get("close"),"close")'
    end = text.find(end_token, start)
    if start < 0 or end < 0:
        raise RuntimeError("Order-book duplicate-dispatch boundaries not found")

    replacement = '''    # BEHZAD_CODE134_STAGE02_BATCH10_V1
    # Iran-market indicators: bind only declared function inputs from source data/parameters.
    if name.startswith("IRAN_"):
        if not isinstance(data, dict):
            raise IndicatorInputError(f"{name} requires a mapping of source-backed inputs")
        try:
            from . import registry as _registry
            _function = _registry.FUNCTIONS.get(name)
            if not callable(_function):
                raise IndicatorInputError(f"Iran indicator is not registered: {name}")
            _signature = inspect.signature(_function)
            _kwargs = {}
            for _param_name, _param in _signature.parameters.items():
                if _param.kind in (_param.VAR_POSITIONAL, _param.VAR_KEYWORD):
                    continue
                if _param_name in params:
                    _kwargs[_param_name] = params[_param_name]
                elif _param_name in data:
                    _kwargs[_param_name] = data[_param_name]
                elif _param.default is _param.empty:
                    raise IndicatorInputError(
                        f"{name} requires input: {_param_name}"
                    )
            return _function(**_kwargs)
        except IndicatorInputError:
            raise
        except Exception as _exc:
            raise IndicatorInputError(f"{name} calculation failed: {_exc}") from _exc

    # Consolidated real-snapshot order-book dispatch; no OHLCV proxy is accepted.
    if name == "ORDER_BOOK_IMBALANCE":
        if not isinstance(data, dict):
            raise IndicatorInputError("ORDER_BOOK_IMBALANCE requires a data mapping")
        _snapshot = data.get("order_book_snapshot", data.get("snapshot"))
        if not isinstance(_snapshot, dict):
            raise IndicatorInputError("ORDER_BOOK_IMBALANCE requires a real order-book snapshot")
        _levels = params.get("levels", 5)
        if isinstance(_levels, bool) or not isinstance(_levels, int) or _levels < 1:
            raise IndicatorInputError("levels must be a positive integer")
        try:
            from . import registry as _registry
            _function = _registry.FUNCTIONS.get(name)
            if not callable(_function):
                raise IndicatorInputError("ORDER_BOOK_IMBALANCE function unavailable")
            _result = _function(_snapshot, levels=_levels)
        except IndicatorInputError:
            raise
        except Exception as _exc:
            raise IndicatorInputError(f"Order-book calculation failed: {_exc}") from _exc
        if not isinstance(_result, dict):
            raise IndicatorInputError("Order-book function returned an invalid result")
        return {
            "indicator": _result,
            "bid_size": _result.get("bid_size"),
            "ask_size": _result.get("ask_size"),
            "imbalance": _result.get("imbalance"),
            "levels": _levels,
            "source": "real_order_book_snapshot",
        }

'''
    # inspect is local to this dispatch to avoid changing module-level imports.
    replacement = replacement.replace(
        "            _signature = inspect.signature(_function)",
        "            import inspect\n            _signature = inspect.signature(_function)"
    )
    updated = text[:start] + replacement + text[end:]
    return updated, {"iran_dispatch_added": True, "orderbook_dispatch_repaired": True,
                     "duplicate_orderbook_blocks_removed": 2}


def sample_for(param_name):
    if param_name == "constituent_returns":
        return [[0.01, 0.02, 0.03], [0.02, 0.01, 0.04]]
    if param_name in {"buyer_count", "seller_count", "retail_buyers", "retail_sellers",
                      "institutional_buyers", "institutional_sellers", "buyer_code_count",
                      "seller_code_count", "buy_trade_count", "sell_trade_count"}:
        return [1, 2, 3]
    return [10.0, 20.0, 30.0]


def run_acceptance_tests():
    sys.path.insert(0, str(ROOT))
    registry = importlib.import_module("src.indicators.registry")
    catalog = importlib.import_module("src.indicators.mother_catalog")
    execution = importlib.import_module("src.indicators.mother_execution")

    iran_keys = {key for key in registry.FUNCTIONS if key.startswith("IRAN_")}
    missing = sorted(EXPECTED_IRAN_KEYS - iran_keys)
    if missing:
        raise AssertionError(f"Iran registry keys missing: {missing}")

    mapped = catalog.build_mapped_catalog(registry.CATALOG)
    iran_rows = [row for row in mapped if row["subgroup"] == "2.10"]
    unmapped = [row["exact_name"] for row in iran_rows if row["implementation_status"] != "implemented"]
    if len(iran_rows) != 25 or unmapped:
        raise AssertionError(f"Mother catalog mapping failure: rows={len(iran_rows)}, unmapped={unmapped}")

    dispatch_count = 0
    for key in sorted(EXPECTED_IRAN_KEYS):
        fn = registry.FUNCTIONS[key]
        signature = inspect.signature(fn)
        data = {}
        params = {}
        for name, parameter in signature.parameters.items():
            if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
                continue
            if name == "period":
                params[name] = 2
            elif parameter.default is parameter.empty:
                data[name] = sample_for(name)
        result = execution.calculate(key, data, **params)
        if result is None:
            raise AssertionError(f"{key} returned None for valid test input")
        dispatch_count += 1

    snapshot = {
        "bids": [{"price": 100.0, "size": 30.0}, {"price": 99.0, "size": 10.0}],
        "asks": [{"price": 101.0, "size": 15.0}, {"price": 102.0, "size": 5.0}],
        "timestamp": "test-source-snapshot",
    }
    book_result = execution.calculate("ORDER_BOOK_IMBALANCE", {"order_book_snapshot": snapshot}, levels=2)
    if book_result.get("source") != "real_order_book_snapshot" or abs(book_result.get("imbalance") - (1.0 / 3.0)) > 1e-12:
        raise AssertionError(f"Order-book calculation mismatch: {book_result}")

    registry.validate_registry()
    return {
        "iran_registry_keys": len(iran_keys),
        "iran_mother_rows": len(iran_rows),
        "iran_unmapped": 0,
        "iran_dispatch_calculations": dispatch_count,
        "orderbook_runtime_test": "PASS",
        "registry_validation": "PASS",
    }


def main():
    report = {
        "code": "CODE134-CODE143",
        "status": "RUNNING",
        "project_root": str(ROOT),
        "database_modified": False,
        "migrations_added": False,
        "steps": {},
        "errors": [],
    }
    originals = {}
    try:
        if not ROOT.is_dir() or not SRC.is_dir():
            raise RuntimeError(f"Project root or src/indicators not found: {ROOT}")
        missing_files = [str(p) for p in TARGETS.values() if not p.is_file()]
        if missing_files:
            raise RuntimeError(f"Required project files missing: {missing_files}")

        # 1. Backup exact target files before any write.
        BACKUP_DIR.mkdir(parents=True, exist_ok=False)
        for key, path in TARGETS.items():
            originals[path] = path.read_bytes()
            shutil.copy2(path, BACKUP_DIR / path.name)
        report["backup"] = str(BACKUP_DIR)
        report["steps"]["01_backup"] = "PASS"

        # 2. Repair the known Batch-5 mother-alias mismatch.
        report["steps"]["02_mother_alias"] = patch_file(TARGETS["catalog"], patch_catalog, "catalog")

        # 3. Register the source-backed order-flow module in the unified registry.
        report["steps"]["03_orderflow_registry"] = patch_file(TARGETS["registry"], patch_registry, "registry")

        # 4. Wire all registered Iran indicators into the central mother execution path.
        report["steps"]["04_iran_dispatch_and_orderbook"] = patch_file(TARGETS["execution"], patch_execution, "execution")

        # 5. Compile all changed modules and the five Iran batches.
        compile_files = list(TARGETS.values()) + [SRC / f"stage02_iran_batch{i}.py" for i in range(1, 6)] + [SRC / "orderflow.py"]
        for path in compile_files:
            if not path.is_file():
                raise RuntimeError(f"Required module missing: {path}")
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
        report["steps"]["05_compile"] = {"status": "PASS", "files": len(compile_files)}

        # 6-10. Runtime registry, catalog, dispatch, numeric and order-book acceptance tests.
        results = run_acceptance_tests()
        report["steps"]["06_registry_25_iran_keys"] = "PASS"
        report["steps"]["07_mother_catalog_25_mappings"] = "PASS"
        report["steps"]["08_iran_dispatch_25_calculations"] = "PASS"
        report["steps"]["09_orderbook_real_snapshot"] = "PASS"
        report["steps"]["10_registry_and_catalog_integrity"] = "PASS"
        report["acceptance"] = results
        report["status"] = "PASS"
        write_report(report)
        print("CODE134-CODE143: PASS")
        print(f"BACKUP: {BACKUP_DIR}")
        print(f"REPORT_JSON: {REPORT_JSON}")
        print(f"REPORT_TEXT: {REPORT_TXT}")
        print("DATABASE_MODIFIED: NO")
        print("MIGRATION_ADDED: NO")
        return 0
    except Exception as exc:
        report["status"] = "FAIL"
        report["errors"].append({"error": repr(exc), "traceback": traceback.format_exc()})
        # Restore every changed target atomically from the in-memory originals.
        for path, content in originals.items():
            try:
                path.write_bytes(content)
            except Exception as restore_exc:
                report["errors"].append({"restore_error": str(path), "detail": repr(restore_exc)})
        report["rollback"] = "ORIGINAL_FILES_RESTORED" if originals else "NO_FILES_CHANGED"
        try:
            write_report(report)
        except Exception:
            pass
        print("CODE134-CODE143: FAIL")
        print(f"ERROR: {repr(exc)}")
        print(f"ROLLBACK: {report['rollback']}")
        print(f"BACKUP: {BACKUP_DIR if BACKUP_DIR.exists() else 'NOT_CREATED'}")
        print(f"REPORT_JSON: {REPORT_JSON}")
        print("DATABASE_MODIFIED: NO")
        print("MIGRATION_ADDED: NO")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
