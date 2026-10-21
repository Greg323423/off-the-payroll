"""Summarize michigan_state_placements.csv into site data.
usage: python -I stats.py <placements.csv> <site_data_dir>"""
import csv
import json
import os
import re
import statistics as st
import sys
from collections import Counter

ANNUAL = {"Hour": 2080, "Week": 52, "Bi-Weekly": 26, "Month": 12, "Year": 1}

# State of Michigan MSP Program Not-To-Exceed Rate Card, revised 4/28/2025 (Knowledge Services)
RATE_CARD = {
    "programmer analyst": [53.76, 68.79, 77.55, 86.77, 90.68, 103.15],
    "programmer": [46.50, 56.14, 68.40, 81.43, 86.77, 94.27],
    "software test analyst": [39.13, 49.86, 58.92, 69.93, 80.57],
    "business analyst": [46.49, 54.31, 62.92, 77.69, 86.57],
    "system analyst": [50.86, 59.30, 63.75, 74.83, 82.13, 92.14],
    "systems analyst": [50.86, 59.30, 63.75, 74.83, 82.13, 92.14],
    "infrastructure solutions architect": [69.12, 76.04, 88.86, 95.28, 110.51],
    "database administrator": [57.12, 71.62, 80.37, 84.95, 93.59],
    "database architect": [68.23, 72.66, 77.72, 94.09],
    "data warehouse architect": [76.18, 91.34, 110.00, 124.00, 136.00],
    "it security analyst": [55.37, 67.59, 81.46],
    "it security architect": [71.31, 82.86, 100.00],
    "network engineer": [52.29, 61.27, 68.71, 82.32],
    "network administrator": [49.56, 54.84, 63.64],
    "network architect": [61.20, 68.69, 86.22],
    "system administrator": [52.65, 63.24, 71.78],
    "project manager": [81.05, 102.53, 109.65],
    "technical writer": [38.50, 43.57, 60.95],
}
SINGLE = {"software solutions architect": 94.90, "cloud architect": 112.44, "cloud engineer": 90.90,
          "senior data engineer": 87.00, "senior data analyst": 76.00, "enterprise architect": 106.65}
TITLE_RE = re.compile(r"\b(" + "|".join(sorted(RATE_CARD, key=len, reverse=True)) + r")\s*(?:level\s*)?([1-6])\b")

# State civil service pay, Compensation Plan Section A, effective 10/1/2026
SOM_PAY = {
    "Info Tech Programmer/Analyst P11 (experienced)": [25.05, 45.97],
    "Info Tech Programmer/Analyst 12 (advanced)": [34.45, 49.53],
    "Info Tech Specialist 14": [38.75, 56.64],
    "Info Tech Specialist 15": [41.93, 61.95],
}


def num(v):
    try:
        return float(str(v).replace(",", "").replace("$", ""))
    except ValueError:
        return None


def hourly(r, field="WAGE_RATE_OF_PAY_FROM", unit="WAGE_UNIT_OF_PAY"):
    v, u = num(r.get(field)), r.get(unit)
    if v is None or u not in ANNUAL:
        return None
    return v * ANNUAL[u] / 2080


def agency(sec):
    s = sec.lower()
    for pat, name in [(r"health|dhhs|mdhhs", "Health & Human Services"), (r"police", "State Police"),
                      (r"transportation|mdot", "Transportation"), (r"treasury", "Treasury"),
                      (r"unemployment|\buia\b|labor|leo\b", "Labor / Unemployment Insurance"),
                      (r"education|\bmde\b|mileap", "Education / MiLEAP"),
                      (r"\bors\b|retirement", "Retirement Services"), (r"correction", "Corrections"),
                      (r"natural res|environment|egle", "Natural Resources / Environment"),
                      (r"lara|licensing", "Licensing & Regulatory Affairs"), (r"insurance|difs", "Insurance & Financial Services"),
                      (r"dtmb|dtmp|technology|budget|epmo", "DTMB (named)")]:
        if re.search(pat, s):
            return name
    return "\"State of Michigan\" (no agency named)"


def pct(a, b):
    return round(100 * a / b) if b else 0


def main(src, out_dir):
    rows = list(csv.DictReader(open(src, encoding="utf-8")))
    sv_all = [r for r in rows if r["cat"] == "staffing_vendor" and r["CASE_STATUS"] == "Certified"]
    act = [r for r in sv_all if r["active_today"] == "Yes"]

    def fq(d):
        y, m = int(d[:4]), int(d[5:7])
        return f"FY{y + (m >= 10)} Q{((m - 10) % 12) // 3 + 1}"

    hw = [h for h in (hourly(r) for r in act) if h]
    lvl = Counter((r.get("PW_WAGE_LEVEL") or "not stated").strip() or "not stated" for r in act)
    at_pw = sum(1 for r in act if hourly(r) and hourly(r, "PREVAILING_WAGE", "PW_UNIT_OF_PAY")
                and hourly(r) <= hourly(r, "PREVAILING_WAGE", "PW_UNIT_OF_PAY") * 1.01)
    with_pw = sum(1 for r in act if hourly(r) and hourly(r, "PREVAILING_WAGE", "PW_UNIT_OF_PAY"))

    # rate card comparison
    matches = []
    for r in act:
        h = hourly(r)
        if not h:
            continue
        t = re.sub(r"[^a-z0-9 ]", " ", r["JOB_TITLE"].lower())
        t = re.sub(r"\s+", " ", t)
        m = TITLE_RE.search(t)
        rate = None
        if m:
            lv = int(m.group(2))
            card = RATE_CARD[m.group(1)]
            if lv <= len(card):
                rate, label = card[lv - 1], f"{m.group(1).title()} {lv}"
        else:
            for k, v in SINGLE.items():
                if k in t:
                    rate, label = v, k.title()
        if rate:
            matches.append({"title": label, "wage": round(h, 2), "nte": rate, "employer": r["EMPLOYER_NAME"].strip(),
                            "gap": round(rate - h, 2), "share": round(h / rate, 3)})

    out_of_state = [r for r in act if r["WORKSITE_STATE"].upper() not in ("MI", "MICHIGAN")]
    emp_states = Counter(r["EMPLOYER_STATE"].upper() for r in {r["EMPLOYER_NAME"].strip().lower(): r for r in act}.values())
    dep_emps = {r["EMPLOYER_NAME"].strip().lower() for r in act if r.get("H_1B_DEPENDENT") == "Yes"}
    all_emps = {r["EMPLOYER_NAME"].strip().lower() for r in act}

    cat_counts = Counter(r["cat"] for r in rows if r["CASE_STATUS"] == "Certified")
    summary = {
        "as_of": "2026-10-13",
        "coverage": "LCA decisions Oct 1, 2023 – Jun 30, 2026",
        "certified_staffing_filings": len(sv_all),
        "staffing_firms": len({r["EMPLOYER_NAME"].strip().lower() for r in sv_all}),
        "active_filings": len(act),
        "active_filings_dedup": len({(r["EMPLOYER_NAME"].strip().lower(), r["JOB_TITLE"].strip().lower(),
                                      r["WAGE_RATE_OF_PAY_FROM"], r["BEGIN_DATE"]) for r in act}),
        "active_firms": len(all_emps),
        "estimate_people": "about 300 (plausibly 250–400)",
        "by_quarter": sorted(Counter(fq(r["DECISION_DATE"]) for r in sv_all).items()),
        "type": {"new": sum(r["NEW_EMPLOYMENT"] not in ("0", "") for r in act),
                 "continuing": sum(r["CONTINUED_EMPLOYMENT"] not in ("0", "") for r in act),
                 "change_employer": sum(r["CHANGE_EMPLOYER"] not in ("0", "") for r in act)},
        "other_categories_certified": dict(cat_counts),
        "state_direct_filings": cat_counts.get("state_direct_hire", 0),
        "wage_hourly": {"n": len(hw), "p25": round(st.quantiles(hw, n=4)[0], 2), "median": round(st.median(hw), 2),
                        "p75": round(st.quantiles(hw, n=4)[2], 2)},
        "wage_annual_median": round(st.median(hw) * 2080),
        "wage_levels": dict(lvl.most_common()),
        "paid_at_prevailing": {"n": at_pw, "of": with_pw, "pct": pct(at_pw, with_pw)},
        "som_pay": SOM_PAY,
        "below_itpa12_max": {"n": sum(h < 49.53 for h in hw), "of": len(hw), "pct": pct(sum(h < 49.53 for h in hw), len(hw))},
        "rate_card_matches": {"n": len(matches), "median_wage": round(st.median([m["wage"] for m in matches]), 2) if matches else None,
                              "median_nte": round(st.median([m["nte"] for m in matches]), 2) if matches else None,
                              "median_share": round(st.median([m["share"] for m in matches]), 3) if matches else None,
                              "by_title": sorted(({"title": t, "n": n,
                                                   "median_wage": round(st.median([m["wage"] for m in matches if m["title"] == t]), 2),
                                                   "nte": next(m["nte"] for m in matches if m["title"] == t)}
                                                  for t, n in Counter(m["title"] for m in matches).most_common()),
                                                 key=lambda d: -d["n"])},
        "out_of_state_worksites": {"n": len(out_of_state), "states": dict(Counter(r["WORKSITE_STATE"].upper() for r in out_of_state))},
        "employer_hq_states": dict(emp_states.most_common()),
        "employers_hq_in_mi": emp_states.get("MI", 0),
        "h1b_dependent_firms": {"n": len(dep_emps), "of": len(all_emps), "pct": pct(len(dep_emps), len(all_emps))},
        "top_employers": Counter(r["EMPLOYER_NAME"].strip() for r in act).most_common(15),
        "agencies": Counter(agency(r["SECONDARY_ENTITY_BUSINESS_NAME"]) for r in act).most_common(),
        "occupations": Counter(r["SOC_TITLE"].strip().title() for r in act).most_common(8),
    }
    os.makedirs(out_dir, exist_ok=True)
    json.dump(summary, open(os.path.join(out_dir, "summary.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k not in ("employer_hq_states",)}, indent=1))

    # public filing list: no raw secondary-entity text (can contain individuals' names)
    with open(os.path.join(out_dir, "filings.csv"), "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        w.writerow(["case_number", "decision_date", "status", "active_today", "category", "employer", "employer_state",
                    "job_title", "occupation", "agency", "worksite_city", "worksite_state", "begin_date", "end_date",
                    "wage_hourly_equiv", "prevailing_wage_level", "h1b_dependent_employer"])
        for r in rows:
            if not r["cat"] in ("staffing_vendor", "large_consultancy", "sub_to_large_consultancy", "state_direct_hire", "mphi_nonprofit"):
                continue
            h = hourly(r)
            w.writerow([r["CASE_NUMBER"], r["DECISION_DATE"], r["CASE_STATUS"], r["active_today"], r["cat"],
                        r["EMPLOYER_NAME"].strip(), r["EMPLOYER_STATE"], r["JOB_TITLE"].strip(), r["SOC_TITLE"].strip(),
                        agency(r["SECONDARY_ENTITY_BUSINESS_NAME"]) if r["cat"] != "state_direct_hire" else "State (direct hire)",
                        r["WORKSITE_CITY"].strip().title(), r["WORKSITE_STATE"], r["BEGIN_DATE"], r["END_DATE"],
                        round(h, 2) if h else "", r.get("PW_WAGE_LEVEL", ""), r.get("H_1B_DEPENDENT", "")])
    json.dump(matches, open(os.path.join(out_dir, "rate_card_matches.json"), "w"), indent=0)
    # same data for the page itself, so it also works when opened straight from disk
    with open(os.path.join(out_dir, "..", "assets", "data.js"), "w", encoding="utf-8") as fo:
        fo.write("window.SITE_DATA = " + json.dumps(summary) + ";\n")


main(sys.argv[1], sys.argv[2])
