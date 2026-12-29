# Heart-Failure Length of Stay at NYC Hospitals, 2024: One-Page Summary

**Question.** For adults hospitalized with heart failure at NYC hospitals, which hospitals keep patients longer than their patients' illness would predict, and what drives the extra days?

**Data.** NYS SPARCS De-Identified Inpatient Discharges, 2024 (2.2M stays statewide). Cohort: 21,970 adult heart-failure stays (APR-DRG 194) at 48 NYC acute-care hospitals. Deaths, transfers, discharges against medical advice, rehab/palliative facilities, and stays of 120+ days are excluded.

**Method.** A Poisson model predicts each patient's expected length of stay from case mix only (APR severity of illness, risk of mortality, age, sex, payer, admission type). Each hospital's **observed ÷ expected (O/E)** ratio is compared with 1.0, using 2,000-sample bootstrap confidence intervals. Hospitals need at least 50 stays to be rated.

## Findings

1. **Real variation remains after adjustment.** O/E ranges from **0.64** (Lincoln) to **1.58** (Bellevue). **14 of 47** hospitals are significantly *longer* than expected, 20 are shorter, and 13 can't be distinguished from average.
2. **The extra days are large.** The 14 longer-than-expected hospitals used **9,879 more bed-days** than their case mix predicts. That's about **27 beds occupied year-round**, or up to **$41M** at average cost per day (an upper bound, since the last days of a stay cost less than the average day).
3. **Post-acute placement is the main driver.** Patients discharged to a nursing home or rehab stay **43% longer than expected** citywide. At the flagged hospitals they are **14% of stays but about 60% of the extra days** (≈5,900 bed-days, ≈16 beds).
4. **Bellevue is the exception.** Most of its extra days come from patients discharged *home*, which suggests social complexity (housing, coverage, follow-up access) rather than nursing-home delays.
5. **Brooklyn is over-represented:** 6 of the 14 flagged hospitals are in Kings County.
6. **Raw averages mislead.** Raw LOS was unrelated to a hospital's share of severe patients (r ≈ 0), and adjustment moved hospitals a median of 5 places in the ranking (up to 15).
7. **Charges aren't costs.** The charge-to-cost markup ranges from 0.6× to 6.5× across hospitals, so all dollar comparisons use estimated cost.

## Recommendations for a flagged hospital

- **Start post-acute referrals on day 1–2** for heart-failure patients likely to need a nursing home, not at medical clearance.
- **Track "medically ready, awaiting placement" days** as a separate metric with an owner.
- **Set up rapid-acceptance or bed-hold agreements** with preferred nursing homes.
- **Benchmark peers:** NYP-Queens (19% to nursing homes) and Maimonides Midwood (23%) send more patients to nursing homes than the city average (12%) and are still *shorter* than expected.

## Limitations

Billing data has no labs, ejection fraction, or frailty scores. Unmeasured social needs may inflate O/E at safety-net hospitals. Costs are estimated with 2021 cost-to-charge ratios. The data covers one year, can't link readmissions, and shows hospital-level associations rather than proven causes.
