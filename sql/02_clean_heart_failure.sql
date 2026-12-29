-- =============================================================================
-- 02_clean_heart_failure.sql
-- Build the analytic cohort: adult heart-failure stays at NYC hospitals, 2024.
--
-- Input : raw_discharges   (all 2.2M SPARCS 2024 inpatient rows, all TEXT)
-- Output: hf_typed         (all heart-failure stays statewide, typed + flags)
--         hf_cohort        (final analytic cohort)
--         hf_tagged        (same, with the exclusion reason per row)
--         cohort_flow      (how many rows each exclusion removed)
--
-- Run:  sqlite3 data/sparcs.db < sql/02_clean_heart_failure.sql
-- =============================================================================

DROP TABLE IF EXISTS hf_typed;
DROP TABLE IF EXISTS hf_cohort;
DROP TABLE IF EXISTS cohort_flow;
DROP TABLE IF EXISTS hf_tagged;

-- -----------------------------------------------------------------------------
-- Step 1. Pull heart failure (APR-DRG 194) and fix column types.
--   * APR-DRG 194 is the grouping hospitals and payers use for HF stays,
--     so it matches how a hospital finance/quality team would define the cohort.
--   * Length of stay is TEXT because stays >= 120 days are coded '120+'.
--     We flag those rather than guess a value.
--   * Charges/costs arrive as TEXT; cast to REAL.
--   * Payer is collapsed from 10 categories to 4 analysis groups.
-- -----------------------------------------------------------------------------
CREATE TABLE hf_typed AS
SELECT
    CAST(permanent_facility_id AS INTEGER)              AS facility_id,
    TRIM(facility_name)                                 AS facility_name,
    health_service_area,
    hospital_county,
    age_group,
    gender,
    race,
    ethnicity,
    type_of_admission,
    patient_disposition,
    emergency_department_indicator = 'Y'                AS ed_admit,

    -- length of stay
    CASE WHEN length_of_stay = '120+' THEN NULL
         ELSE CAST(length_of_stay AS INTEGER) END       AS los_days,
    length_of_stay = '120+'                             AS los_capped,

    -- severity: APR-DRG Severity of Illness (1-4) and Risk of Mortality (1-4)
    CAST(apr_severity_of_illness_code AS INTEGER)       AS soi,
    CASE apr_risk_of_mortality
         WHEN 'Minor' THEN 1 WHEN 'Moderate' THEN 2
         WHEN 'Major' THEN 3 WHEN 'Extreme'  THEN 4
    END                                                 AS rom,

    -- payer, collapsed
    payment_typology_1                                  AS payer_raw,
    CASE
        WHEN payment_typology_1 = 'Medicare' THEN 'Medicare'
        WHEN payment_typology_1 = 'Medicaid' THEN 'Medicaid'
        WHEN payment_typology_1 IN ('Private Health Insurance',
                                    'Blue Cross/Blue Shield',
                                    'Managed Care, Unspecified') THEN 'Commercial'
        ELSE 'Other/Self-pay'
    END                                                 AS payer,

    CAST(total_charges AS REAL)                         AS total_charges,
    CAST(total_costs   AS REAL)                         AS total_costs
FROM raw_discharges
WHERE apr_drg_code = '194';


-- -----------------------------------------------------------------------------
-- Step 2. Tag every heart-failure stay with the FIRST exclusion rule it fails.
--   One CASE expression = one place to read/change the cohort definition.
--   Exclusions follow common length-of-stay benchmarking practice:
--   * Transfer, death or AMA discharge ends the stay for reasons other than
--     the hospital finishing treatment, so it would distort LOS comparisons.
--   * Specialty facilities: the NYSDOH overview lists Article 28 facilities
--     whose discharges are mostly rehab / life-support. Calvary Hospital
--     (palliative care) appears under two IDs - 10223 (on the list) and 1175
--     ("Calvary Hospital Inc", same organization) - so both are removed.
-- -----------------------------------------------------------------------------
DROP TABLE IF EXISTS hf_tagged;
CREATE TABLE hf_tagged AS
SELECT *,
    CASE
        WHEN COALESCE(health_service_area, '') <> 'New York City'
            THEN '1 Hospital outside NYC (or location redacted)'
        WHEN facility_id IN (340, 775, 831, 968, 1046, 1138, 1460, 1486,
                             9431, 10223, 1175)
            THEN '2 Rehab / palliative specialty facility'
        WHEN age_group = '0-17'
            THEN '3 Pediatric patient'
        WHEN patient_disposition IN ('Expired', 'Short-term Hospital',
                                     'Left Against Medical Advice')
            THEN '4 Died, transferred to another acute hospital, or left AMA'
        WHEN los_capped = 1
            THEN '5 Stay of 120+ days (exact length unknown)'
        WHEN soi NOT BETWEEN 1 AND 4 OR rom NOT BETWEEN 1 AND 4
             OR soi IS NULL OR rom IS NULL OR NOT total_costs > 0
            THEN '6 Missing severity, mortality risk or cost'
    END AS exclusion_reason
FROM hf_typed;


-- -----------------------------------------------------------------------------
-- Step 3. Cohort flow (waterfall): rows remaining after each rule.
--   Uses a window function to turn per-reason counts into a running total.
-- -----------------------------------------------------------------------------
CREATE TABLE cohort_flow AS
WITH removed AS (
    SELECT exclusion_reason AS step, COUNT(*) AS n_removed
    FROM hf_tagged
    WHERE exclusion_reason IS NOT NULL
    GROUP BY exclusion_reason
)
SELECT '0a All SPARCS 2024 inpatient discharges' AS step,
       NULL AS n_removed,
       (SELECT COUNT(*) FROM raw_discharges) AS n_remaining
UNION ALL
SELECT '0b Heart failure stays (APR-DRG 194), statewide', NULL,
       (SELECT COUNT(*) FROM hf_tagged)
UNION ALL
SELECT step, n_removed,
       (SELECT COUNT(*) FROM hf_tagged)
         - SUM(n_removed) OVER (ORDER BY step ROWS UNBOUNDED PRECEDING)
FROM removed
ORDER BY step;


-- -----------------------------------------------------------------------------
-- Step 4. Final analytic cohort.
-- -----------------------------------------------------------------------------
CREATE TABLE hf_cohort AS
SELECT * FROM hf_tagged WHERE exclusion_reason IS NULL;

CREATE INDEX idx_hf_cohort_facility ON hf_cohort(facility_id);
