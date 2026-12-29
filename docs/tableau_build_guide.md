# Tableau Public dashboard: build guide

The analysis writes three Tableau-ready files to `outputs/tableau/`. Building the dashboard yourself in Tableau Public (free) is part of the portfolio, because it shows you can turn analysis into a tool for non-technical people. Plan on about 2–3 hours.

| File | Grain | Use it for |
|---|---|---|
| `hospital_scorecard.csv` | 1 row per hospital (48) | O/E, CIs, flags, costs, patient mix |
| `excess_days_by_destination.csv` | hospital × discharge destination | Where each hospital's extra days come from |
| `hf_stays_with_expected.csv` | 1 row per stay (21,970) | Drill-downs and filters (payer, age, severity) |

## Setup

1. Open Tableau Public → **Connect → Text file** → `hospital_scorecard.csv`.
2. Add the other two files as **separate data sources**. Don't join them, since they have different grains. Relate them on `facility_id` when you need to.
3. In the scorecard, filter `los_flag` ≠ "Too few stays to rate" (this keeps 47 hospitals).

## Sheet 1: O/E caterpillar (the main view)

- Rows: `facility_name`, sorted by `los_oe` descending.
- Columns: `los_oe` as a circle mark.
- Error bars: drag `los_oe_ci_low` to Columns, choose **Dual axis**, then **Synchronize axis**. On the second axis, use a **Gantt bar** with size = `los_oe_ci_high - los_oe_ci_low` (calculated field).
- Color: `los_flag` → Longer `#ec4647`, As expected `#a8a8a8`, Shorter `#257de0`.
- Reference line at constant **1.0**, dashed, labeled "Expected".
- Tooltip: hospital, stays, observed vs expected mean LOS, O/E with CI, excess bed-days.

## Sheet 2: Where are the extra days? (stacked bar)

- Source: `excess_days_by_destination.csv`.
- Rows: `facility_name`. Columns: SUM(`excess_days`). Color: `discharge_group`.
- Use this as the **target of a dashboard action** from Sheet 1. Clicking a hospital should filter this sheet.

## Sheet 3: KPI tiles

Big numbers (Text marks): **47** hospitals rated · **14** longer than expected · **9,879** extra bed-days · **60%** from nursing-home/rehab discharges.

## Sheet 4: Charges vs cost (optional)

Lollipop of `charge_to_cost_ratio` by hospital, to support the "why we used cost" story.

## Dashboard layout (1200 × 900)

```
┌──────────────────────────────────────────────────────────┐
│ Title: Which NYC hospitals keep heart-failure patients   │
│ longer than expected?   [Borough filter] [Flag filter]   │
├──────────────┬──────────────┬──────────────┬─────────────┤
│ KPI          │ KPI          │ KPI          │ KPI         │
├──────────────────────────────┬───────────────────────────┤
│ Sheet 1: caterpillar         │ Sheet 2: extra days by    │
│ (click a hospital →)         │ destination (filtered)    │
│                              │                           │
├──────────────────────────────┴───────────────────────────┤
│ Footnote: method + source + link to GitHub               │
└──────────────────────────────────────────────────────────┘
```

- **Filters** (apply to all sheets): `county` (borough) and `los_flag`.
- **Action:** Dashboard → Actions → Filter, source = Sheet 1, target = Sheet 2, on select.
- **Footnote text:** "Risk-adjusted for APR severity, mortality risk, age, sex, payer and admission type (Poisson GLM). 95% bootstrap CIs. Source: NYSDOH SPARCS 2024 de-identified inpatient discharges."

Publish to Tableau Public, then paste the link into the README under **Dashboard**.
