import json
import math
import statistics
import inspect
import traceback
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path.cwd()
REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

report = {
    "audit": "STAGE02_ROLLING_STD_NUMERICAL_AUDIT_CODE117",
    "generated_at": datetime.now(timezone.utc).isoformat(),
    "database_modified": False,
    "migration_added": False,
    "tests": []
}

def close(a, b):
    try:
        return math.isclose(
            float(a), float(b),
            rel_tol=1e-8,
            abs_tol=1e-10
        )
    except Exception:
        return False

try:
    from src.indicators import advanced

    fn = getattr(advanced, "rolling_std", None)

    report["source_file"] = str(
        Path(inspect.getfile(advanced))
    )

    report["callable"] = callable(fn)

    if callable(fn):
        report["signature"] = str(inspect.signature(fn))
        report["source_line"] = inspect.getsourcelines(fn)[1]
        report["source_code"] = inspect.getsource(fn)

        cases = [
            ("constant", [5, 5, 5, 5], 3),
            ("ascending", [1, 2, 3, 4, 5], 3),
            ("negative", [-5, -3, -1, 1, 3], 3),
            ("period_one", [1, 2, 3], 1),
            ("short_input", [1, 2], 3),
            ("decimal", [1.5, 2.5, 3.5, 4.5], 2),
        ]

        for name, values, period in cases:
            item = {
                "name": name,
                "values": values,
                "period": period
            }

            try:
                result = fn(values, period)

                if hasattr(result, "tolist"):
                    result = result.tolist()

                item["actual"] = result

                actual = (
                    list(result)
                    if isinstance(result, (list, tuple))
                    else [result]
                )

                if len(values) >= period and period > 1:
                    expected_population = [
                        statistics.pstdev(
                            values[i-period+1:i+1]
                        )
                        for i in range(period-1, len(values))
                    ]

                    expected_sample = [
                        statistics.stdev(
                            values[i-period+1:i+1]
                        )
                        for i in range(period-1, len(values))
                    ]

                    item["expected_population"] = expected_population
                    item["expected_sample"] = expected_sample

                    numeric = [
                        x for x in actual
                        if isinstance(x, (int, float))
                    ]

                    item["matches_population"] = (
                        len(numeric) == len(expected_population)
                        and all(
                            close(a, b)
                            for a, b in zip(
                                numeric, expected_population
                            )
                        )
                    )

                    item["matches_sample"] = (
                        len(numeric) == len(expected_sample)
                        and all(
                            close(a, b)
                            for a, b in zip(
                                numeric, expected_sample
                            )
                        )
                    )

                item["status"] = "EXECUTED"

            except Exception as exc:
                item["status"] = "ERROR"
                item["error"] = repr(exc)

            report["tests"].append(item)

    else:
        report["error"] = "rolling_std is not callable"

except Exception as exc:
    report["import_error"] = repr(exc)
    report["traceback"] = traceback.format_exc()

stamp = datetime.now().strftime("%Y%m%dT%H%M%S")

json_path = REPORTS / (
    f"STAGE02_ROLLING_STD_CODE117_{stamp}.json"
)

text_path = REPORTS / (
    f"STAGE02_ROLLING_STD_CODE117_{stamp}.txt"
)

json_path.write_text(
    json.dumps(report, ensure_ascii=False, indent=2, default=str),
    encoding="utf-8"
)

with text_path.open("w", encoding="utf-8") as f:
    f.write("STAGE02 ROLLING STD NUMERICAL AUDIT CODE117\n\n")
    f.write(json.dumps(report, ensure_ascii=False, indent=2, default=str))

print("\nSTAGE02_ROLLING_STD_CODE117: COMPLETE")
print("CALLABLE:", report.get("callable", False))
print("SIGNATURE:", report.get("signature", "N/A"))

for test in report.get("tests", []):
    print("\nTEST:", test["name"])
    print("STATUS:", test["status"])
    print("ACTUAL:", test.get("actual", test.get("error")))
    print("POPULATION_MATCH:", test.get("matches_population", "N/A"))
    print("SAMPLE_MATCH:", test.get("matches_sample", "N/A"))

print("\nDATABASE_MODIFIED: NO")
print("MIGRATION_ADDED: NO")
print("JSON_REPORT:", json_path)
print("TEXT_REPORT:", text_path)
