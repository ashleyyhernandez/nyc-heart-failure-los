-- =============================================================================
-- 03_hospital_summary.sql
-- Unadjusted ("raw") hospital-level summary of the heart-failure cohort.
-- This is what a naive comparison looks like, before risk adjustment.
-- Shows: CTEs, aggregation, window functions (RANK, percent of total, running
-- comparison to the city-wide mean).
--
-- Run:  sqlite3 -header -csv data/sparcs.db < sql/03_hospital_summary.sql
-- =============================================================================

DROP TABLE IF EXISTS hospital_raw_summary;

CREATE TABLE hospital_raw_summary AS
WITH per_hospital AS (
    SELECT
        facility_id,
        facility_name,
        hospital_county                                  AS borough_county,
        COUNT(*)                                         AS n_stays,
        AVG(los_days)                                    AS mean_los,
        AVG(total_costs)                                 AS mean_cost,
        AVG(total_charges)                               AS mean_charges,
        SUM(total_costs) / SUM(los_days)                 AS cost_per_day,
        AVG(soi >= 3)                                    AS pct_major_extreme_soi,
        AVG(age_group = '70 or Older')                   AS pct_age_70_plus,
        AVG(payer = 'Medicaid')                          AS pct_medicaid,
        AVG(patient_disposition = 'Skilled Nursing Home') AS pct_to_snf
    FROM hf_cohort
    GROUP BY facility_id, facility_name, hospital_county
),
city AS (
    SELECT AVG(los_days) AS city_mean_los FROM hf_cohort
)
SELECT
    p.*,
    p.mean_los - c.city_mean_los                         AS los_diff_vs_city,
    p.n_stays * 1.0 / SUM(p.n_stays) OVER ()             AS share_of_city_volume,
    RANK() OVER (ORDER BY p.mean_los DESC)               AS rank_raw_los,
    p.mean_charges / p.mean_cost                         AS charge_to_cost_ratio
FROM per_hospital p
CROSS JOIN city c;

-- Peek: 10 largest HF programs in the city
SELECT facility_name, borough_county, n_stays,
       ROUND(mean_los, 2) AS mean_los, ROUND(mean_cost) AS mean_cost,
       ROUND(pct_major_extreme_soi, 3) AS pct_sev, rank_raw_los
FROM hospital_raw_summary
ORDER BY n_stays DESC
LIMIT 10;
