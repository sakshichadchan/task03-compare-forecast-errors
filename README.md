# Task 03: Compare forecast errors

ML Engineer Internship, Curriculum V2. This is a simulated demand forecasting project. **All data is synthetic practice data.**

**Main deliverable:** [`output/error_comparison.csv`](output/error_comparison.csv), with a readable version in `output/error_report.html`

## 1. Problem statement

Task 02 made two simple forecasts of daily units: the **last value** (units on the day before) and a **moving average** (mean of the 7 days before). One overall score can hide where a forecast goes wrong.

This task calculates MAE and RMSE **for each product (SKU)** and inspects the errors on **promotion days**. All errors are in units, and error means forecast minus actual.

- **MAE:** the average size of a miss.
- **RMSE:** similar, but large misses count more.
- **Bias:** the average error. Below zero means the forecast is too low.

## 2. Results

### Errors for each SKU

The test period is 2026-02-10 to 2026-02-23. Lower MAE and RMSE are better.

| SKU | Days | Last value MAE | Moving average MAE | Last value RMSE | Moving average RMSE |
|---|---|---|---|---|---|
| SKU-01 | 14 | 4.00 | **3.66** | 5.62 | **4.82** |
| SKU-02 | 13 | 4.77 | **3.48** | 5.20 | **4.22** |
| SKU-03 | 13 | 4.46 | **4.14** | 5.25 | **4.50** |
| All | 40 | 4.40 | **3.76** | 5.37 | **4.53** |

The moving average has the lower MAE and RMSE for every SKU. SKU-01 has the largest gap between RMSE and MAE for both forecasts, which means it has a few unusually large misses.

### Promotion errors

![Average error by SKU and day type](output/promotion_errors.svg)

| All SKUs | Days | Last value MAE | Last value bias | Moving average MAE | Moving average bias |
|---|---|---|---|---|---|
| Promotion | 18 | 5.33 | -3.22 | 4.02 | -3.47 |
| No promotion | 22 | 3.64 | +2.18 | 3.55 | +0.83 |

1. **Both forecasts are too low on promotion days, for every SKU.** The moving average was too low on 15 of 18 promotion days, and the last value on 12 of 18. Neither forecast knows that a promotion is running.
2. **The size of the miss is not always larger on promotion days.** For the moving average, MAE doubles for SKU-01 (5.12 against 2.57), but it is lower on promotion days for SKU-02 (3.19 against 3.73) and SKU-03 (3.76 against 4.47). The steady problem is the direction, not the size.
3. **The last value reacts one day late.** On the day a promotion starts it is 4.82 units too low on average. On the day after a promotion it is 3.09 units too high, because it repeats the promotion level.

**Suggested next step:** use the promotion flag in the forecast, because the errors on promotion days lean the same way.

## 3. Requirements and where each is met

| Requirement | Where |
|---|---|
| MAE and RMSE for each SKU | `output/error_comparison.csv`, section 2 |
| Inspect promotion errors | Section 2, `output/promotion_change_errors.csv`, chart |
| Error comparison | `output/error_comparison.csv`, `output/error_report.html` |
| Begin from the preceding task output | `data/task02_output/holdout_forecasts.csv` |
| Use `practice-data.csv`, keep the original, use a working copy | `data/original/`, `data/working/` |
| Do not silently replace missing values | Test T02 |
| Normal, missing and constraint-violation tests | T01, T02 and T03 |
| Expected result, observed result and evidence | `validation/` |
| Assumptions, setup and limitations | Sections 4, 6 and 8 |

## 4. Setup and how to run

You need Python 3.8 or newer. It was tested with Python 3.12 on Windows 10. **There are no packages to install.**

**On Windows:** double-click `RUN_PROJECT.bat`. It runs the comparison and the tests, then opens the report in your browser.

**From a terminal in this folder:**

```
py src/compare_errors.py
py src/run_validation.py
```

On Mac or Linux, use `python3` instead of `py`.

## 5. Workflow from original to output

1. `data/original/practice-data.csv` is the supplied input. It is never changed.
2. Task 02 used it to make `data/task02_output/holdout_forecasts.csv`.
3. This project copies the Task 02 file to `data/working/` and checks every row against the rules in section 6.
4. It compares all units and promotion values with `practice-data.csv`, and recalculates both forecasts from earlier days. All 40 rows match.
5. It calculates the errors, then MAE, RMSE and bias for each SKU and day type.
6. It saves the results in `output/` and the tests in `validation/`.

| Output file | Contents |
|---|---|
| `output/error_comparison.csv` | **Main deliverable:** measures by SKU, day type and forecast |
| `output/promotion_change_errors.csv` | Measures when a promotion starts, continues or has just ended |
| `output/daily_errors.csv` | The error for every day and SKU |
| `output/error_report.html` | All results on one page |
| `output/promotion_errors.svg` | The chart above |

## 6. Assumptions and decisions

| Field | Meaning | Rule |
|---|---|---|
| `date` | Day of the record | Real date, `YYYY-MM-DD` |
| `sku` | Synthetic product identifier, kept as text | Required |
| `units` | Units, a fictional practice value | Whole number, 0 or more |
| `promotion` | Promotion, a fictional practice value | `1` on a promotion day, `0` otherwise |

- **One record per SKU per date.** A file that breaks a rule stops the program with a clear message.
- **Blank values are never filled.** A day with blank units or a blank forecast is listed but not scored. A blank promotion gets its own "promotion unknown" group.
- **Only the next-day forecasts are used.** Task 02 also tested a forecast that is never updated. It is left out because the next-day forecast was the main test.
- **Bias is added to MAE and RMSE,** because those two do not show whether a forecast is too high or too low.
- **Every row counts equally** in the "ALL" results.

**Changes to the data:** none. No supplied value was edited, filled or removed.

## 7. Validation

| Test | What it checks | Result |
|---|---|---|
| T01 | Normal input: the number of days scored for each SKU and day type | Pass |
| T02 | Missing values are reported and never filled | Pass |
| T03 | Constraint violation: negative units stop the program | Pass |
| T04 | A completely empty file stops with a clear message | Pass |
| T05 | MAE, RMSE and bias match an answer worked out by hand | Pass |
| T06 | An altered actual value is noticed | Pass |
| T07 | All 16 scores match those Task 02 calculated separately with pandas | Pass |

T01 to T03 are the cases in the supplied template. T04 to T07 are extra.

- `validation/validation_results.csv`: the completed template
- `validation/validation_log.txt`: a readable test log
- `validation/evidence/`: evidence for each test
- `data/synthetic/`: test inputs created for this project and labelled `SYNTHETIC`

## 8. Limitations

- There are only 6 promotion days for each SKU, so the results for a single SKU could be chance.
- One 14-day period was tested. Another period could give different numbers.
- The results show that errors differ on promotion days. They do not prove that promotions are the only cause, because units were also rising during this period.
- The size and type of each promotion are not in the data.
- SKU-02 and SKU-03 have no record on 2026-02-23, so they have 13 days and SKU-01 has 14.

## 9. Submission checklist

- [x] Error comparison is present
- [x] Input and output files open and are identifiable
- [x] README covers tools, steps, assumptions and limitations
- [x] MAE and RMSE are calculated for each SKU, and promotion errors are inspected
- [x] At least three validation cases with expected, observed and evidence
- [x] No passwords, keys, personal or confidential data
- [x] Test logs are readable and sample data is labelled synthetic
- [ ] Repository or shared link works (do this when submitting)
