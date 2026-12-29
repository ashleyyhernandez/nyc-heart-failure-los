"""Static figures for the README and write-up (outputs/figures/*.png).

Usage:  python src/05_figures.py
"""
from pathlib import Path
import json

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# Palette (colorblind-validated). Diverging: red = longer, blue = shorter.
RED, BLUE, GRAY = "#ec4647", "#257de0", "#a8a8a8"
ORANGE = "#f47230"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
FLAG_COLOR = {
    "Longer than expected": RED,
    "As expected": GRAY,
    "Shorter than expected": BLUE,
}

plt.rcParams.update({
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 10,
    "text.color": INK,
    "axes.labelcolor": INK2,
    "axes.edgecolor": AXIS,
    "axes.linewidth": 1,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "axes.axisbelow": True,
    "grid.color": GRID,
    "grid.linewidth": 1,
    "xtick.color": INK2,
    "ytick.color": INK2,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "figure.dpi": 100,
    "savefig.dpi": 200,
    "savefig.bbox": "tight",
    "savefig.facecolor": "white",
})


def short(name: str) -> str:
    """Readable hospital labels for charts."""
    fixes = {
        "MONTEFIORE MED CENTER - JACK D WEILER HOSP OF A EINSTEIN COLLEGE DIV":
            "Montefiore - Weiler (Einstein)",
        "MONTEFIORE MEDICAL CENTER - HENRY & LUCY MOSES DIV": "Montefiore - Moses",
        "MONTEFIORE MEDICAL CENTER-WAKEFIELD HOSPITAL": "Montefiore - Wakefield",
        "NEW YORK-PRESBYTERIAN HOSPITAL - COLUMBIA PRESBYTERIAN CENTER":
            "NYP - Columbia",
        "NEW YORK-PRESBYTERIAN HOSPITAL - NEW YORK WEILL CORNELL CENTER":
            "NYP - Weill Cornell",
        "NEW YORK-PRESBYTERIAN HOSPITAL - ALLEN HOSPITAL": "NYP - Allen",
        "NEW YORK-PRESBYTERIAN/LOWER MANHATTAN HOSPITAL": "NYP - Lower Manhattan",
        "NEWYORK-PRESBYTERIAN BROOKLYN METHODIST HOSPITAL": "NYP - Brooklyn Methodist",
        "NEWYORK-PRESBYTERIAN/QUEENS": "NYP - Queens",
        "MOUNT SINAI HOSPITAL - MOUNT SINAI HOSPITAL OF QUEENS": "Mount Sinai Queens",
        "MEMORIAL HOSPITAL FOR CANCER AND ALLIED DISEASES": "Memorial Sloan Kettering",
        "BROOKLYN HOSPITAL CENTER - DOWNTOWN CAMPUS": "Brooklyn Hospital Center",
        "ST JOHNS EPISCOPAL HOSPITAL SO SHORE": "St. John's Episcopal",
        "STATEN ISLAND UNIVERSITY HOSP-NORTH": "SIUH - North",
        "STATEN ISLAND UNIVERSITY HOSPITAL PRINCE'S BAY": "SIUH - Prince's Bay",
        "LINCOLN MEDICAL & MENTAL HEALTH CENTER": "Lincoln Medical Center",
        "WOODHULL MEDICAL & MENTAL HEALTH CENTER": "Woodhull Medical Center",
    }
    if name in fixes:
        return fixes[name]
    t = name.title().replace("Nyu", "NYU").replace("Sbh", "SBH")
    return t.replace(" Hospital Center", "").replace(" Medical Center", "")


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=13, fontweight="bold", pad=24, color=INK)
    ax.text(0, 1.015, sub, transform=ax.transAxes, fontsize=9.5, color=INK2,
            va="bottom")


def source(ax, text="Source: NYSDOH SPARCS De-Identified Inpatient Discharges, 2024. "
                     "Adults, APR-DRG 194 (heart failure), NYC hospitals."):
    ax.annotate(text, xy=(0, 0), xycoords="axes fraction", xytext=(0, -44),
                textcoords="offset points", fontsize=8, color=INK2, ha="left",
                va="top", annotation_clip=False)


# -----------------------------------------------------------------------------
def fig_caterpillar(sc: pd.DataFrame) -> None:
    """Risk-adjusted O/E with 95% bootstrap CI, every rated hospital."""
    d = sc[sc.n_stays >= 50].sort_values("los_oe").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.5, 11))
    y = np.arange(len(d))
    for i, r in d.iterrows():
        c = FLAG_COLOR[r.los_flag]
        ax.plot([r.los_oe_ci_low, r.los_oe_ci_high], [i, i], color=c, lw=2,
                solid_capstyle="round", alpha=0.55)
        ax.scatter(r.los_oe, i, s=46, color=c, edgecolor="white", linewidth=1.5,
                   zorder=3)
    ax.axvline(1, color=INK2, lw=1.5, ls=(0, (6, 4)), zorder=1)
    ax.text(1.005, -0.6, "Expected (1.0)", color=INK2, fontsize=8.5,
            va="center")
    ax.set_yticks(y, [short(n) for n in d.facility_name], fontsize=8.5)
    ax.set_ylim(-0.8, len(d) - 0.2)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.1f}×"))
    ax.set_xlabel("Observed ÷ expected length of stay (dot = estimate, line = 95% CI)")
    title(ax, "Which NYC hospitals keep heart-failure patients longer than expected?",
          "Length of stay after adjusting for severity, mortality risk, age, sex, "
          "payer and admission type")
    handles = [plt.Line2D([], [], marker="o", ls="", color=c, markersize=7,
                          label=f"{k} ({(d.los_flag == k).sum()})")
               for k, c in FLAG_COLOR.items()]
    ax.legend(handles=handles, loc="lower right", frameon=False, fontsize=9)
    source(ax, "Source: NYSDOH SPARCS 2024. 47 NYC hospitals with ≥50 adult heart-"
                "failure stays. CI from 2,000 patient-level bootstrap resamples.")
    fig.savefig(FIG / "01_risk_adjusted_los_by_hospital.png")
    plt.close(fig)


# -----------------------------------------------------------------------------
def fig_destination(city: pd.DataFrame) -> None:
    """City-wide O/E by discharge destination."""
    d = city.drop(index="Other", errors="ignore").sort_values("oe")
    fig, ax = plt.subplots(figsize=(8.5, 3.6))
    colors = [RED if v > 1.05 else BLUE if v < 0.95 else GRAY for v in d.oe]
    ax.barh(d.index, d.oe - 1, left=1, height=0.55, color=colors)
    ax.axvline(1, color=INK2, lw=1.5, ls=(0, (6, 4)))
    for i, (lab, r) in enumerate(d.iterrows()):
        off = 0.012 if r.oe >= 1 else -0.012
        ax.text(r.oe + off, i, f"{r.oe:.2f}×   (n={int(r.n):,})", va="center",
                ha="left" if r.oe >= 1 else "right", fontsize=9, color=INK)
    ax.set_xlim(0.5, 1.65)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.1f}×"))
    ax.set_xlabel("Observed ÷ expected length of stay")
    title(ax, "Patients going to a nursing home or rehab stay 43% longer than expected",
          "All NYC adult heart-failure stays, grouped by where the patient went after "
          "discharge")
    source(ax)
    fig.savefig(FIG / "02_los_by_discharge_destination.png")
    plt.close(fig)


# -----------------------------------------------------------------------------
def fig_excess_split(sc: pd.DataFrame, dest: pd.DataFrame) -> None:
    """For hospitals flagged 'longer': excess days from SNF/rehab vs everyone else."""
    longer = sc[sc.los_flag == "Longer than expected"]
    sub = dest[dest.facility_id.isin(longer.facility_id)].copy()
    sub["bucket"] = np.where(sub.discharge_group == "Nursing home / rehab",
                             "Nursing home / rehab", "All other discharges")
    piv = (sub.pivot_table(index="facility_name", columns="bucket",
                           values="excess_days", aggfunc="sum")
              .fillna(0))
    piv["total"] = piv.sum(axis=1)
    piv = piv.sort_values("total")
    fig, ax = plt.subplots(figsize=(8.5, 6.2))
    y = np.arange(len(piv))
    h = 0.36
    ax.barh(y + h / 2, piv["Nursing home / rehab"], height=h, color=ORANGE,
            label="Patients discharged to nursing home / rehab")
    ax.barh(y - h / 2, piv["All other discharges"], height=h, color=BLUE,
            label="All other patients")
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(y, [short(n) for n in piv.index], fontsize=9)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax.set_xlabel("Extra bed-days in 2024 (observed − expected)")
    tot_snf = piv["Nursing home / rehab"].sum()
    tot = piv["total"].sum()
    title(ax, f"{tot_snf / tot:.0%} of the extra days come from patients waiting on "
              "post-acute care",
          f"The 14 hospitals rated 'longer than expected': {tot:,.0f} extra bed-days "
          "in total")
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    source(ax)
    fig.savefig(FIG / "03_excess_days_snf_vs_other.png")
    plt.close(fig)


# -----------------------------------------------------------------------------
def fig_funnel(sc: pd.DataFrame, dispersion: float) -> None:
    """Funnel plot: O/E vs expected bed-days, with overdispersed-Poisson limits."""
    d = sc[sc.n_stays >= 50].copy()
    d["expected_days"] = d.expected_mean_los * d.n_stays
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    e = np.linspace(d.expected_days.min() * 0.8, d.expected_days.max() * 1.05, 300)
    for z, lab in [(1.96, "95% limit"), (3.09, "99.8% limit")]:
        band = z * np.sqrt(dispersion / e)
        ls = (0, (6, 4)) if z < 3 else (0, (2, 3))
        ax.plot(e, 1 + band, color=INK2, lw=1.2, ls=ls)
        ax.plot(e, 1 - band, color=INK2, lw=1.2, ls=ls)
        ax.text(e[-1], 1 + band[-1], f" {lab}", fontsize=8, color=INK2, va="center")
    ax.axhline(1, color=AXIS, lw=1)
    for k, c in FLAG_COLOR.items():
        s = d[d.los_flag == k]
        ax.scatter(s.expected_days, s.los_oe, s=50, color=c, edgecolor="white",
                   linewidth=1.5, zorder=3, label=k)
    for _, r in d.nlargest(3, "los_oe").iterrows():
        ax.annotate(short(r.facility_name), (r.expected_days, r.los_oe),
                    xytext=(6, 4), textcoords="offset points", fontsize=8.5)
    for _, r in d.nsmallest(2, "los_oe").iterrows():
        ax.annotate(short(r.facility_name), (r.expected_days, r.los_oe),
                    xytext=(6, -10), textcoords="offset points", fontsize=8.5)
    ax.xaxis.set_major_formatter(mtick.StrMethodFormatter("{x:,.0f}"))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.1f}×"))
    ax.set_xlabel("Expected bed-days (hospital size × case mix)")
    ax.set_ylabel("Observed ÷ expected LOS")
    title(ax, "Funnel plot: the variation is far bigger than chance would produce",
          "Points outside the funnel differ from the city average by more than "
          "random noise for a hospital of that size")
    ax.legend(loc="upper right", frameon=False, fontsize=9)
    source(ax, "Source: NYSDOH SPARCS 2024. Colors = bootstrap-CI rating; limits = "
                "overdispersed Poisson (φ = %.1f). The two methods disagree only for "
                "points sitting on a limit." % dispersion)
    fig.savefig(FIG / "04_funnel_plot.png")
    plt.close(fig)


# -----------------------------------------------------------------------------
def fig_charges(sc: pd.DataFrame) -> None:
    """Charges vs costs: why charges are a bad yardstick."""
    d = sc[sc.n_stays >= 50].sort_values("charge_to_cost_ratio").reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(8.5, 10.5))
    ax.hlines(range(len(d)), 0, d.charge_to_cost_ratio, color=GRID, lw=2)
    ax.scatter(d.charge_to_cost_ratio, range(len(d)), s=40, color=BLUE,
               edgecolor="white", linewidth=1.5, zorder=3)
    for i in [0, len(d) - 1]:
        r = d.iloc[i]
        ax.text(r.charge_to_cost_ratio + 0.1, i, f"{r.charge_to_cost_ratio:.1f}×",
                va="center", fontsize=9)
    ax.axvline(1, color=INK2, lw=1.5, ls=(0, (6, 4)))
    ax.text(1.05, -0.9, "Charges = cost", fontsize=8.5, color=INK2)
    ax.set_yticks(range(len(d)), [short(n) for n in d.facility_name], fontsize=8.5)
    ax.set_ylim(-1.2, len(d) - 0.4)
    ax.grid(axis="y", visible=False)
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:.0f}×"))
    ax.set_xlabel("Total charges ÷ estimated cost, heart-failure stays")
    lo, hi = d.charge_to_cost_ratio.min(), d.charge_to_cost_ratio.max()
    title(ax, "Hospital 'charges' are list prices, not what care costs",
          f"Markup ranges from {lo:.1f}× to {hi:.1f}× across hospitals - so this "
          "analysis compares estimated costs, not charges")
    source(ax)
    fig.savefig(FIG / "05_charge_to_cost_ratio.png")
    plt.close(fig)


def main() -> None:
    sc = pd.read_csv(PROC / "hospital_scorecard.csv")
    dest = pd.read_csv(PROC / "excess_days_by_destination.csv")
    city = pd.read_csv(PROC / "los_by_discharge_destination.csv", index_col=0)
    summary = json.loads((PROC / "summary.json").read_text())

    fig_caterpillar(sc)
    fig_destination(city)
    fig_excess_split(sc, dest)
    fig_funnel(sc, summary["pearson_dispersion"])
    fig_charges(sc)
    print("Saved:", *sorted(p.name for p in FIG.glob("*.png")), sep="\n  ")


if __name__ == "__main__":
    main()
