"""Task 03 - Compare forecast errors.

Reads the Task 02 forecasts, checks them against practice-data.csv, then
calculates MAE and RMSE for each SKU and inspects errors on promotion days.

Run from the project folder:
    py src/compare_errors.py
"""

import csv
import html
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
ORIGINAL = PROJECT / "data" / "original" / "practice-data.csv"
TASK02 = PROJECT / "data" / "task02_output" / "holdout_forecasts.csv"
WORKING = PROJECT / "data" / "working" / "holdout_forecasts_working_copy.csv"
OUTPUT = PROJECT / "output"

DATA_FIELDS = ["date", "sku", "units", "promotion"]
MODELS = {"last_value": "Last value", "moving_average": "Moving average"}
DAY_TYPES = {"1": "promotion", "0": "no promotion", "": "promotion unknown"}
WINDOW = 7   # days in the Task 02 moving average


class InputError(Exception):
    """The input breaks a documented constraint."""


# ---------------------------------------------------------------- input checks

def is_date(text):
    try:
        return date.fromisoformat(text).isoformat() == text
    except ValueError:
        return False


def is_number(text):
    whole, _, decimals = text.partition(".")
    return text.isascii() and whole.isdigit() and (decimals.isdigit() or "." not in text)


def read_csv(path, fields):
    """Read a CSV as text and stop with a clear message if a constraint is broken."""
    with Path(path).open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise InputError("input file is empty")
        missing = [f for f in fields if f not in reader.fieldnames]
        if missing:
            raise InputError(f"missing column(s): {', '.join(missing)}")
        rows = [{f: (r[f] or "").strip() for f in fields} for r in reader]
    if not rows:
        raise InputError("input file has no data rows")

    seen = set()
    for number, row in enumerate(rows, start=2):     # row 1 is the header
        key = (row.get("test"), row["sku"], row["date"])
        problem = None
        if not is_date(row["date"]):
            problem = "date must be a real YYYY-MM-DD date"
        elif not row["sku"]:
            problem = "sku is required"
        elif row["units"] and not (row["units"].isascii() and row["units"].isdigit()):
            problem = "units must be a whole number of 0 or more"
        elif row["promotion"] not in DAY_TYPES:
            problem = "promotion must be 0 or 1"
        elif any(row.get(m) and not is_number(row[m]) for m in MODELS):
            problem = "a forecast must be a number of 0 or more"
        elif key in seen:
            problem = "only one record per sku and date is allowed"
        if problem:
            raise InputError(f"{problem} (file row {number})")
        seen.add(key)
    return rows


def load_forecasts(path):
    """Return the next-day forecasts made in Task 02."""
    rows = read_csv(path, ["test", *DATA_FIELDS, *MODELS])
    rows = [r for r in rows if r["test"] == "next_day"]
    if not rows:
        raise InputError("no next-day forecasts found")
    return rows


def check_against_source(forecasts, source):
    """Confirm the Task 02 file agrees with practice-data.csv.

    Units and promotion must be identical, and both forecasts are recalculated
    from earlier days only.
    """
    history = {(r["sku"], r["date"]): r for r in source}

    def units_before(row, days):
        day = date.fromisoformat(row["date"]) - timedelta(days=days)
        found = history.get((row["sku"], day.isoformat()))
        return float(found["units"]) if found and found["units"] else None

    for row in forecasts:
        name = f"{row['sku']} on {row['date']}"
        original = history.get((row["sku"], row["date"]))
        if original is None:
            raise InputError(f"{name} is not in practice-data.csv")
        for field in ("units", "promotion"):
            if row[field] != original[field]:
                raise InputError(f"{field} for {name} differs from practice-data.csv")
        earlier = [units_before(row, d) for d in range(1, WINDOW + 1)]
        expected = {"last_value": earlier[0],
                    "moving_average": None if None in earlier else sum(earlier) / WINDOW}
        for model, value in expected.items():
            given = float(row[model]) if row[model] else None
            same = given == value if None in (given, value) else abs(given - value) < 0.0001
            if not same:
                raise InputError(f"{model} for {name} does not match practice-data.csv")


# ---------------------------------------------------------------- error measures

def add_errors(forecasts):
    """Add error = forecast - actual. Rows with a blank are kept but not scored."""
    result = []
    for row in forecasts:
        blanks = [f for f in ("units", *MODELS) if row[f] == ""]
        row = {**row, "day_type": DAY_TYPES[row["promotion"]],
               "status": f"not scored: {', '.join(blanks)} blank" if blanks else "scored"}
        for model in MODELS:
            row[f"{model}_error"] = "" if blanks else float(row[model]) - int(row["units"])
        result.append(row)
    return result


def measure(errors):
    """MAE, RMSE and bias for a list of errors."""
    n = len(errors)
    return {
        "days": n,
        "MAE": sum(abs(e) for e in errors) / n,
        "RMSE": (sum(e * e for e in errors) / n) ** 0.5,
        "bias": sum(errors) / n,
        "too_low": sum(e < 0 for e in errors),
        "too_high": sum(e > 0 for e in errors),
    }


def compare(rows):
    """Measures for every SKU, day type and baseline. This is the main output."""
    scored = [r for r in rows if r["status"] == "scored"]
    table = []
    for sku in [*sorted({r["sku"] for r in scored}), "ALL"]:
        for day_type in ["all days", *DAY_TYPES.values()]:
            group = [r for r in scored if sku in (r["sku"], "ALL")
                     and day_type in (r["day_type"], "all days")]
            for model, label in MODELS.items():
                if group:
                    table.append({"sku": sku, "day_type": day_type, "baseline": label,
                                  **measure([r[f"{model}_error"] for r in group])})
    return table


def compare_changes(rows, source):
    """Measures grouped by whether a promotion ran yesterday and today."""
    promotion = {(r["sku"], r["date"]): r["promotion"] for r in source}
    names = {("0", "1"): "promotion starts", ("1", "1"): "promotion continues",
             ("1", "0"): "day after a promotion", ("0", "0"): "no promotion on either day"}
    groups = {name: [] for name in names.values()}
    for row in rows:
        yesterday = (date.fromisoformat(row["date"]) - timedelta(days=1)).isoformat()
        name = names.get((promotion.get((row["sku"], yesterday)), row["promotion"]))
        if row["status"] == "scored" and name:
            groups[name].append(row)
    return [{"situation": name, "baseline": label, **measure([r[f"{m}_error"] for r in group])}
            for name, group in groups.items() if group for m, label in MODELS.items()]


# ---------------------------------------------------------------- output files

def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: f"{v:.4f}" if isinstance(v, float) else v for k, v in row.items()})


def pick(table, **wanted):
    return next(r for r in table if all(r[k] == v for k, v in wanted.items()))


def draw_chart(table):
    """SVG column chart: average error on promotion and other days, for each SKU."""
    ink, muted, grid = "#191919", "#666666", "#e7e7e7"
    colors = {"promotion": "#f47230", "no promotion": "#257de0"}
    skus = sorted({r["sku"] for r in table} - {"ALL"})
    zero, scale, panel = 206, 26, 400
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 860 386" role="img" '
           'aria-label="Average forecast error by SKU and day type" '
           'font-family="Segoe UI, Arial, sans-serif" font-size="13">',
           '<rect width="860" height="386" fill="#ffffff"/>',
           f'<text x="20" y="28" font-size="17" font-weight="600" fill="{ink}">'
           'Both baselines forecast too low on promotion days</text>',
           f'<text x="20" y="48" fill="{muted}">Average error in units (forecast minus actual). '
           'Below zero means too low. Synthetic data.</text>']
    for i, (day_type, color) in enumerate(colors.items()):
        x = 20 + i * 130
        out.append(f'<rect x="{x}" y="60" width="12" height="12" rx="2" fill="{color}"/>'
                   f'<text x="{x + 18}" y="71" fill="{muted}">{day_type.capitalize()}</text>')
    for p, label in enumerate(MODELS.values()):
        left = 50 + p * panel
        out.append(f'<text x="{left}" y="98" font-weight="600" fill="{ink}">{label}</text>')
        for tick in (-4, -2, 0, 2):
            y = zero - tick * scale
            out.append(f'<line x1="{left}" x2="{left + 350}" y1="{y}" y2="{y}" '
                       f'stroke="{"#c2c2c2" if tick == 0 else grid}"/>'
                       f'<text x="{left - 8}" y="{y + 4}" text-anchor="end" fill="{muted}">{tick}</text>')
        for s, sku in enumerate(skus):
            center = left + 60 + s * 115
            for b, (day_type, color) in enumerate(colors.items()):
                row = next((r for r in table if (r["sku"], r["day_type"], r["baseline"])
                            == (sku, day_type, label)), None)
                if row is None:
                    continue
                height, x = abs(row["bias"]) * scale, center - 25 + b * 26
                r = min(4, height)
                if row["bias"] < 0:
                    end, text_y = zero + height, zero + height + 15
                    path = f"M{x},{zero}V{end - r:.1f}q0,{r} {r},{r}h{24 - 2 * r}q{r},0 {r},-{r}V{zero}z"
                else:
                    end, text_y = zero - height, zero - height - 5
                    path = f"M{x},{zero}V{end + r:.1f}q0,-{r} {r},-{r}h{24 - 2 * r}q{r},0 {r},{r}V{zero}z"
                out.append(f'<path d="{path}" fill="{color}"><title>{sku}, {day_type}: '
                           f'{row["bias"]:+.2f} units over {row["days"]} days</title></path>'
                           f'<text x="{x + 12}" y="{text_y:.1f}" text-anchor="middle" font-size="11" '
                           f'fill="{ink}">{row["bias"]:+.1f}</text>')
            out.append(f'<text x="{center}" y="366" text-anchor="middle" fill="{ink}">{sku}</text>')
    return "\n".join([*out, "</svg>"]) + "\n"


def html_table(headers, rows):
    cells = lambda tag, values: "".join(f"<{tag}>{html.escape(str(v))}</{tag}>" for v in values)
    return (f"<table><tr>{cells('th', headers)}</tr>"
            + "".join(f"<tr>{cells('td', r)}</tr>" for r in rows) + "</table>")


def build_report(rows, table, changes, chart):
    two = lambda value: f"{value:.2f}"
    overall = {label: pick(table, sku="ALL", day_type="all days", baseline=label)
               for label in MODELS.values()}
    promo = [r for r in table if r["sku"] == "ALL" and r["day_type"] == "promotion"]
    main = [[r["sku"], r["baseline"], r["days"], two(r["MAE"]), two(r["RMSE"]), f"{r['bias']:+.2f}"]
            for r in table if r["day_type"] == "all days"]
    split = [[r["sku"], r["day_type"], r["baseline"], r["days"], two(r["MAE"]), two(r["RMSE"]),
              f"{r['bias']:+.2f}", r["too_low"], r["too_high"]]
             for r in table if r["day_type"] != "all days"]
    change = [[r["situation"], r["baseline"], r["days"], two(r["MAE"]), two(r["RMSE"]),
               f"{r['bias']:+.2f}"] for r in changes]
    largest = sorted((r for r in rows if r["status"] == "scored"),
                     key=lambda r: -abs(r["moving_average_error"]))[:5]
    largest = [[r["date"], r["sku"], r["day_type"], r["units"], two(float(r["moving_average"])),
                f"{r['moving_average_error']:+.2f}"] for r in largest]
    skipped = [f"{r['sku']} {r['date']} ({r['status']})" for r in rows if r["status"] != "scored"]
    sentences = "".join(
        f"<li>{r['baseline']}: too low on {r['too_low']} of {r['days']} promotion days, "
        f"by {-r['bias']:.2f} units on average across those days.</li>" if r["bias"] < 0 else
        f"<li>{r['baseline']}: not too low on average on promotion days.</li>" for r in promo)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Task 03: Error comparison</title>
<style>
body {{ font: 16px/1.5 "Segoe UI", Arial, sans-serif; color: #191919; max-width: 900px; margin: 32px auto; padding: 0 20px; }}
h1 {{ font-size: 28px; }} h2 {{ font-size: 20px; margin-top: 36px; }}
table {{ border-collapse: collapse; margin: 12px 0; font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; padding: 6px 14px 6px 0; border-bottom: 1px solid #e7e7e7; }}
th {{ color: #666666; font-weight: 600; }} svg {{ width: 100%; height: auto; }}
</style></head><body>
<h1>Task 03: Error comparison</h1>
<p>Simulated demand forecasting project. <strong>All data is synthetic.</strong> Next-day forecasts for
{min(r['date'] for r in rows)} to {max(r['date'] for r in rows)}. All errors are in units.</p>
<ul><li><strong>MAE</strong>: average size of a miss.</li>
<li><strong>RMSE</strong>: like MAE, but large misses count more.</li>
<li><strong>Bias</strong>: average of forecast minus actual. Below zero means the forecast is too low.</li></ul>
<h2>1. Errors for each SKU</h2>
<p>Overall MAE: moving average {two(overall['Moving average']['MAE'])}, last value {two(overall['Last value']['MAE'])}.</p>
{html_table(['SKU', 'Baseline', 'Days', 'MAE', 'RMSE', 'Bias'], main)}
<h2>2. Promotion errors</h2><ul>{sentences}</ul>
{chart}
{html_table(['SKU', 'Day type', 'Baseline', 'Days', 'MAE', 'RMSE', 'Bias', 'Days too low', 'Days too high'], split)}
<h2>3. When a promotion starts or ends</h2>
<p>All SKUs together, grouped by whether a promotion ran yesterday and today.</p>
{html_table(['Situation', 'Baseline', 'Days', 'MAE', 'RMSE', 'Bias'], change)}
<h2>4. Five largest moving-average misses</h2>
{html_table(['Date', 'SKU', 'Day type', 'Actual', 'Forecast', 'Error'], largest)}
<h2>5. Days not scored</h2><p>{html.escape('; '.join(skipped)) or 'None. No values were missing.'}</p>
<p>Decisions, assumptions and limitations are in README.md.</p>
</body></html>
"""


def main():
    try:
        # Work on a separate copy so the Task 02 output is never touched.
        WORKING.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(TASK02, WORKING)
        forecasts = load_forecasts(WORKING)
        source = read_csv(ORIGINAL, DATA_FIELDS)
        check_against_source(forecasts, source)
    except (InputError, FileNotFoundError) as error:
        print(f"INPUT ERROR: {error}", file=sys.stderr)
        return 1

    rows = add_errors(forecasts)
    table, changes = compare(rows), compare_changes(rows, source)
    chart = draw_chart(table)
    OUTPUT.mkdir(exist_ok=True)
    write_csv(OUTPUT / "error_comparison.csv", table)
    write_csv(OUTPUT / "promotion_change_errors.csv", changes)
    write_csv(OUTPUT / "daily_errors.csv", rows)
    (OUTPUT / "promotion_errors.svg").write_text(chart, encoding="utf-8")
    (OUTPUT / "error_report.html").write_text(
        build_report(rows, table, changes, chart), encoding="utf-8")

    print(f"Checked {len(forecasts)} Task 02 forecasts against practice-data.csv: all match")
    print(f"\n{'SKU':8}{'Baseline':17}{'Days':>5}{'MAE':>8}{'RMSE':>8}{'Bias':>8}")
    for day_type in ("all days", "promotion", "no promotion"):
        print(f"-- {day_type}")
        for r in table:
            if r["day_type"] == day_type:
                print(f"{r['sku']:8}{r['baseline']:17}{r['days']:>5}{r['MAE']:>8.2f}"
                      f"{r['RMSE']:>8.2f}{r['bias']:>+8.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
