"""Run the validation cases and record expected vs observed results.

"pass" is written only when the observed result is identical to the expected one.

Run from the project folder:
    py src/run_validation.py
"""

import csv
import sys

sys.dont_write_bytecode = True   # keep the project folder clean

from compare_errors import (DATA_FIELDS, ORIGINAL, PROJECT, TASK02, InputError, add_errors,
                            check_against_source, compare, load_forecasts, pick, read_csv, write_csv)

SYNTHETIC = PROJECT / "data" / "synthetic"
VALIDATION = PROJECT / "validation"
EVIDENCE = VALIDATION / "evidence"
TASK02_METRICS = PROJECT / "data" / "task02_output" / "baseline_metrics.csv"


def stopped(case, action):
    """Run an action that should be refused. Save and return its message."""
    try:
        action()
        message = "no error raised"
    except InputError as error:
        message = f"stopped: {error}"
    (EVIDENCE / f"{case}.txt").write_text(message + "\n", encoding="utf-8")
    return message


def real_table():
    return compare(add_errors(load_forecasts(TASK02)))


def t01():
    table = real_table()
    write_csv(EVIDENCE / "T01.csv", table)
    days = {r["sku"]: r["days"] for r in table if r["day_type"] == "all days"}
    split = {t: pick(table, sku="ALL", day_type=t)["days"] for t in ("promotion", "no promotion")}
    return (f"{days['ALL']} days scored: " + ", ".join(f"{s} {n}" for s, n in days.items() if s != "ALL")
            + f"; {split['promotion']} promotion days, {split['no promotion']} other days")


def t02():
    rows = add_errors(load_forecasts(SYNTHETIC / "SYNTHETIC_missing_values.csv"))
    write_csv(EVIDENCE / "T02.csv", rows)
    table = compare(rows)
    scored = sum(r["status"] == "scored" for r in rows)
    skipped = "; ".join(f"{r['date']} {r['status']}" for r in rows if r["status"] != "scored")
    unknown = pick(table, sku="SKU-A", day_type="promotion unknown")["days"]
    return f"{scored} of {len(rows)} days scored; {skipped}; {unknown} day in its own 'promotion unknown' group"


def t03():
    return stopped("T03", lambda: load_forecasts(SYNTHETIC / "SYNTHETIC_negative_units.csv"))


def t04():
    empty = SYNTHETIC / "SYNTHETIC_empty.csv"
    empty.write_text("")          # recreated because some upload tools skip empty files
    return stopped("T04", lambda: load_forecasts(empty))


def t05():
    table = compare(add_errors(load_forecasts(SYNTHETIC / "SYNTHETIC_known_answer.csv")))
    write_csv(EVIDENCE / "T05.csv", table)
    parts = []
    for day_type in ("all days", "promotion"):
        r = pick(table, sku="SKU-A", day_type=day_type, baseline="Last value")
        parts.append(f"{day_type}: MAE {r['MAE']:.4f}, RMSE {r['RMSE']:.4f}, bias {r['bias']:.4f}")
    return "; ".join(parts)


def t06():
    rows = load_forecasts(TASK02)
    rows[0] = {**rows[0], "units": "99"}       # one actual value altered on purpose
    return stopped("T06", lambda: check_against_source(rows, read_csv(ORIGINAL, DATA_FIELDS)))


def t07():
    """Compare with the scores that Task 02 calculated separately with pandas."""
    table, log, same = real_table(), [], 0
    with TASK02_METRICS.open(newline="", encoding="utf-8") as handle:
        earlier = [r for r in csv.DictReader(handle) if r["test"] == "next_day"]
    for r in earlier:
        ours = pick(table, sku=r["sku"], day_type="all days", baseline=r["baseline"])
        for name in ("MAE", "RMSE"):
            match = abs(ours[name] - float(r[name])) < 0.0001
            same += match
            log.append(f"{r['sku']} {r['baseline']} {name}: Task 02 {float(r[name]):.4f}, "
                       f"Task 03 {ours[name]:.4f}, {'same' if match else 'DIFFERENT'}")
    (EVIDENCE / "T07.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    return f"{same} of {len(log)} scores match Task 02"


# Expected results were worked out by hand from the input files.
CASES = [
    ("T01", "Normal input", t01, "T01.csv",
     "40 days scored: SKU-01 14, SKU-02 13, SKU-03 13; 18 promotion days, 22 other days"),
    ("T02", "Missing or empty input", t02, "T02.csv",
     "3 of 4 days scored; 2026-01-02 not scored: units blank; "
     "1 day in its own 'promotion unknown' group"),
    ("T03", "Constraint violation", t03, "T03.txt",
     "stopped: units must be a whole number of 0 or more (file row 3)"),
    ("T04", "Completely empty file", t04, "T04.txt", "stopped: input file is empty"),
    ("T05", "Known answer", t05, "T05.csv",
     "all days: MAE 3.0000, RMSE 3.5355, bias -1.5000; "
     "promotion: MAE 4.5000, RMSE 4.5277, bias -4.5000"),
    ("T06", "Altered actual value", t06, "T06.txt",
     "stopped: units for SKU-01 on 2026-02-10 differs from practice-data.csv"),
    ("T07", "Agreement with Task 02", t07, "T07.txt", "16 of 16 scores match Task 02"),
]


def main():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    results, log = [], ["VALIDATION LOG (test files are synthetic)", ""]
    for test_id, name, check, evidence, expected in CASES:
        try:
            observed = check()
        except Exception as error:     # a crash is a failed test, not a hidden one
            observed = f"test crashed: {type(error).__name__}: {error}"
        status = "pass" if observed == expected else "fail"
        results.append({"test_id": test_id, "test_case": name, "expected": expected,
                        "observed": observed, "pass_fail": status,
                        "evidence": f"validation/evidence/{evidence}"})
        log += [f"{test_id} {name}: {status.upper()}", f"  expected: {expected}",
                f"  observed: {observed}", f"  evidence: validation/evidence/{evidence}", ""]
    passed = sum(r["pass_fail"] == "pass" for r in results)
    log.append(f"{passed} of {len(results)} cases passed")
    write_csv(VALIDATION / "validation_results.csv", results)   # same columns as the template
    (VALIDATION / "validation_log.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
