"""Risk-adjusted length of stay (and cost) for NYC heart-failure hospitals.

Method (indirect standardization, the approach used in hospital benchmarking):
  1. Fit a patient-level model that predicts LOS from case mix only:
     APR severity of illness, APR risk of mortality, age group, sex, payer,
     and admission type. The hospital is NOT in the model.
  2. Each patient's prediction = the LOS an "average NYC hospital" would
     produce for that patient.
  3. For each hospital: O/E = sum(observed LOS) / sum(expected LOS).
     O/E 1.20 = stays 20% longer than expected for that hospital's patients.
  4. 95% CI from a patient-level bootstrap (2,000 resamples per hospital).
     Flag a hospital only when the whole CI is above or below 1.
  5. Excess bed-days = observed - expected; translate to dollars with the
     hospital's own cost per day.

Usage:  python src/04_risk_adjust.py
"""
from pathlib import Path
import json
import sqlite3

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import statsmodels.api as sm
from sklearn.model_selection import KFold

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "sparcs.db"
OUT = ROOT / "data" / "processed"
TABLEAU = ROOT / "outputs" / "tableau"
OUT.mkdir(parents=True, exist_ok=True)
TABLEAU.mkdir(parents=True, exist_ok=True)

MIN_STAYS = 50          # hospitals below this volume are too noisy to rank
N_BOOT = 2_000
RNG = np.random.default_rng(2024)

CASE_MIX = (
    "C(soi) + C(rom) + C(age_group) + male + C(payer) + C(admit_type)"
)


def load() -> pd.DataFrame:
    con = sqlite3.connect(DB)
    df = pd.read_sql("SELECT * FROM hf_cohort", con)
    con.close()
    df["admit_type"] = np.where(
        df["type_of_admission"].isin(["Emergency", "Urgent", "Trauma"]),
        "Unplanned", "Planned/Other",
    )
    df["male"] = (df["gender"] == "M").astype(int)  # a few "U" (unknown) -> 0
    return df


def fit_los(df: pd.DataFrame):
    """Poisson GLM, log link. With the canonical link, sum(expected) equals
    sum(observed) over the fitting data, so the city-wide O/E is exactly 1."""
    return smf.glm(f"los_days ~ {CASE_MIX}", df, family=sm.families.Poisson()).fit()


def fit_cost(df: pd.DataFrame):
    """Gamma GLM, log link - standard for right-skewed cost data."""
    return smf.glm(
        f"total_costs ~ {CASE_MIX}", df,
        family=sm.families.Gamma(sm.families.links.Log()),
    ).fit()


def cv_check(df: pd.DataFrame) -> dict:
    """5-fold CV: does case mix actually predict LOS better than the mean?"""
    maes, base_maes, r2s = [], [], []
    for tr, te in KFold(5, shuffle=True, random_state=0).split(df):
        train, test = df.iloc[tr], df.iloc[te]
        pred = fit_los(train).predict(test)
        y = test["los_days"]
        maes.append(np.mean(np.abs(y - pred)))
        base_maes.append(np.mean(np.abs(y - train["los_days"].mean())))
        r2s.append(1 - np.sum((y - pred) ** 2) / np.sum((y - y.mean()) ** 2))
    return {
        "cv_mae_model": round(float(np.mean(maes)), 3),
        "cv_mae_mean_only": round(float(np.mean(base_maes)), 3),
        "cv_r2": round(float(np.mean(r2s)), 3),
    }


def boot_ci(obs: np.ndarray, exp: np.ndarray) -> tuple[float, float]:
    n = len(obs)
    idx = RNG.integers(0, n, size=(N_BOOT, n))
    ratios = obs[idx].sum(axis=1) / exp[idx].sum(axis=1)
    lo, hi = np.percentile(ratios, [2.5, 97.5])
    return float(lo), float(hi)


def main() -> None:
    df = load()
    print(f"Cohort: {len(df):,} stays, {df.facility_id.nunique()} hospitals")

    los_model = fit_los(df)
    cost_model = fit_cost(df)
    df["exp_los"] = los_model.predict(df)
    df["exp_cost"] = cost_model.predict(df)
    # Gamma-log is not sum-preserving; rescale so city-wide O/E = 1 for cost too
    df["exp_cost"] *= df["total_costs"].sum() / df["exp_cost"].sum()

    metrics = cv_check(df)
    metrics["pearson_dispersion"] = round(
        float(los_model.pearson_chi2 / los_model.df_resid), 3
    )
    print("Model check:", metrics)

    # Rate ratios: how much each case-mix factor multiplies expected LOS
    rr = (
        pd.DataFrame({
            "term": los_model.params.index,
            "rate_ratio": np.exp(los_model.params.values),
            "ci_low": np.exp(los_model.conf_int()[0].values),
            "ci_high": np.exp(los_model.conf_int()[1].values),
            "p_value": los_model.pvalues.values,
        })
        .query("term != 'Intercept'")
        .round(4)
    )
    rr.to_csv(OUT / "los_model_rate_ratios.csv", index=False)

    # ---- hospital scorecard -------------------------------------------------
    rows = []
    for (fid, name, county), g in df.groupby(
        ["facility_id", "facility_name", "hospital_county"]
    ):
        n = len(g)
        obs, exp = g["los_days"].to_numpy(float), g["exp_los"].to_numpy(float)
        oe = obs.sum() / exp.sum()
        lo, hi = boot_ci(obs, exp) if n >= MIN_STAYS else (np.nan, np.nan)
        cost_per_day = g["total_costs"].sum() / obs.sum()
        rows.append({
            "facility_id": fid,
            "facility_name": name,
            "county": county,
            "n_stays": n,
            "observed_mean_los": obs.mean(),
            "expected_mean_los": exp.mean(),
            "los_oe": oe,
            "los_oe_ci_low": lo,
            "los_oe_ci_high": hi,
            "excess_bed_days": obs.sum() - exp.sum(),
            "cost_per_day": cost_per_day,
            "excess_cost_from_los": (obs.sum() - exp.sum()) * cost_per_day,
            "observed_mean_cost": g["total_costs"].mean(),
            "expected_mean_cost": g["exp_cost"].mean(),
            "cost_oe": g["total_costs"].sum() / g["exp_cost"].sum(),
            "mean_charges": g["total_charges"].mean(),
            "charge_to_cost_ratio": g["total_charges"].sum() / g["total_costs"].sum(),
            "pct_major_extreme_soi": (g["soi"] >= 3).mean(),
            "pct_age_70_plus": (g["age_group"] == "70 or Older").mean(),
            "pct_medicaid": (g["payer"] == "Medicaid").mean(),
            "pct_to_snf": (g["patient_disposition"] == "Skilled Nursing Home").mean(),
            "pct_home_health": (
                g["patient_disposition"] == "Home w/ Home Health Services"
            ).mean(),
            "pct_home_self_care": (g["patient_disposition"] == "Home or Self Care").mean(),
        })
    sc = pd.DataFrame(rows)

    def flag(r):
        if r.n_stays < MIN_STAYS:
            return "Too few stays to rate"
        if r.los_oe_ci_low > 1:
            return "Longer than expected"
        if r.los_oe_ci_high < 1:
            return "Shorter than expected"
        return "As expected"

    sc["los_flag"] = sc.apply(flag, axis=1)
    rated = sc["n_stays"] >= MIN_STAYS
    sc.loc[rated, "rank_raw_los"] = sc.loc[rated, "observed_mean_los"].rank(
        ascending=False, method="min")
    sc.loc[rated, "rank_adjusted_los"] = sc.loc[rated, "los_oe"].rank(
        ascending=False, method="min")
    sc["rank_change"] = sc["rank_raw_los"] - sc["rank_adjusted_los"]
    sc = sc.sort_values("los_oe", ascending=False)
    sc.round(4).to_csv(OUT / "hospital_scorecard.csv", index=False)
    sc.round(4).to_csv(TABLEAU / "hospital_scorecard.csv", index=False)

    # Patient-level extract for Tableau (public, de-identified data)
    keep = ["facility_id", "facility_name", "hospital_county", "age_group",
            "gender", "race", "ethnicity", "payer", "admit_type", "soi", "rom",
            "patient_disposition", "los_days", "exp_los", "total_costs",
            "exp_cost", "total_charges"]
    df[keep].round(3).to_csv(TABLEAU / "hf_stays_with_expected.csv", index=False)

    # ---- where do the extra days come from? ---------------------------------
    # Split each hospital's (observed - expected) bed-days by where patients
    # went after discharge. Excess concentrated in nursing-home / rehab
    # discharges points at post-acute placement delays, not clinical care.
    df["discharge_group"] = df["patient_disposition"].map({
        "Home or Self Care": "Home (self-care)",
        "Home w/ Home Health Services": "Home with home health",
        "Skilled Nursing Home": "Nursing home / rehab",
        "Inpatient Rehabilitation Facility": "Nursing home / rehab",
        "Medicaid Cert Nursing Facility": "Nursing home / rehab",
        "Facility w/ Custodial/Supportive Care": "Nursing home / rehab",
        "Medicare Cert Long Term Care Hospital": "Nursing home / rehab",
        "Hosp Basd Medicare Approved Swing Bed": "Nursing home / rehab",
        "Hospice - Home": "Hospice",
        "Hospice - Medical Facility": "Hospice",
    }).fillna("Other")
    by_dest = (
        df.groupby(["facility_id", "facility_name", "discharge_group"])
          .agg(n_stays=("los_days", "size"), observed_days=("los_days", "sum"),
               expected_days=("exp_los", "sum"))
          .reset_index()
    )
    by_dest["excess_days"] = by_dest["observed_days"] - by_dest["expected_days"]
    by_dest["oe"] = by_dest["observed_days"] / by_dest["expected_days"]
    by_dest.round(3).to_csv(OUT / "excess_days_by_destination.csv", index=False)
    by_dest.round(3).to_csv(TABLEAU / "excess_days_by_destination.csv", index=False)

    city_dest = (
        df.groupby("discharge_group")
          .agg(n=("los_days", "size"), mean_los=("los_days", "mean"),
               observed_days=("los_days", "sum"), expected_days=("exp_los", "sum"))
    )
    city_dest["oe"] = city_dest["observed_days"] / city_dest["expected_days"]
    city_dest["excess_days"] = city_dest["observed_days"] - city_dest["expected_days"]
    city_dest = city_dest.sort_values("oe", ascending=False)
    city_dest.round(3).to_csv(OUT / "los_by_discharge_destination.csv")

    # ---- headline numbers for the write-up ----------------------------------
    r = sc[rated]
    long_ = r[r.los_flag == "Longer than expected"]
    long_ids = set(long_.facility_id)
    snf = by_dest[by_dest.discharge_group == "Nursing home / rehab"]
    long_excess_total = long_.excess_bed_days.sum()
    long_excess_snf = snf[snf.facility_id.isin(long_ids)].excess_days.sum()
    long_snf_share_of_stays = (
        snf[snf.facility_id.isin(long_ids)].n_stays.sum() / long_.n_stays.sum()
    )
    corr_snf = float(np.corrcoef(r["los_oe"], r["pct_to_snf"])[0, 1])
    corr_sev_raw = float(np.corrcoef(r["observed_mean_los"], r["pct_major_extreme_soi"])[0, 1])

    summary = {
        "n_stays": int(len(df)),
        "n_hospitals": int(df.facility_id.nunique()),
        "n_rated_hospitals": int(rated.sum()),
        "city_mean_los": round(float(df.los_days.mean()), 2),
        "city_median_los": float(df.los_days.median()),
        "city_mean_cost": round(float(df.total_costs.mean())),
        "flag_counts": sc.los_flag.value_counts().to_dict(),
        "oe_range": [round(float(r.los_oe.min()), 3), round(float(r.los_oe.max()), 3)],
        "excess_bed_days_longer_group": round(float(long_.excess_bed_days.sum())),
        "excess_cost_longer_group": round(float(long_.excess_cost_from_los.sum())),
        "longer_group_share_of_excess_from_snf_rehab": round(
            float(long_excess_snf / long_excess_total), 3),
        "longer_group_share_of_stays_to_snf_rehab": round(
            float(long_snf_share_of_stays), 3),
        "city_oe_by_destination": city_dest["oe"].round(3).to_dict(),
        "corr_oe_vs_pct_snf": round(corr_snf, 3),
        "corr_raw_los_vs_pct_severe": round(corr_sev_raw, 3),
        "median_abs_rank_change": float(r.rank_change.abs().median()),
        "max_abs_rank_change": float(r.rank_change.abs().max()),
        "charge_to_cost_range": [round(float(r.charge_to_cost_ratio.min()), 2),
                                 round(float(r.charge_to_cost_ratio.max()), 2)],
        "corr_los_oe_vs_cost_oe": round(float(np.corrcoef(r.los_oe, r.cost_oe)[0, 1]), 3),
        **metrics,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
