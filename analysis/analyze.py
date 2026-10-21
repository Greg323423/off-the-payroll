"""Classify LCA hits that place workers with Michigan state government.
usage: python -I analyze.py <out_dir> <hits1.csv> [hits2.csv ...]"""
import csv
import datetime as dt
import os
import re
import sys
from collections import Counter, defaultdict

MI_GOV = re.compile(
    r"state of mich|\bdtmb\b|dtmp|department of technology,? management|dept\.? of technology,? management|"
    r"knowledge services|michigan (department|dept)|michigan state police|\bmdhhs\b|dhhs|"
    r"unemployment insurance|michigan .{0,25}agency|\bmdot\b|\bmde\b",
    re.I,
)
OTHER_STATE = re.compile(r"maryland|utah|california|\bny\b|new york|texas|ohio|indiana", re.I)
UNIV = re.compile(r"universit|college", re.I)
MPHI = re.compile(r"michigan public health institute", re.I)
BIG_CONSULT = re.compile(r"^\W*(deloitte|accenture|ibm\b|cognizant|infosys|tata consult|gainwell|conduent|"
                         r"maximus|optum|fast enterprises|cgi\b|unisys|kpmg|ernst|pwc|pricewaterhouse)", re.I)
STATE_EMPLOYER = re.compile(r"^(state of michigan|michigan department|michigan dept)", re.I)


def xl_date(v):
    try:
        return (dt.date(1899, 12, 30) + dt.timedelta(days=float(v))).isoformat()
    except (TypeError, ValueError):
        return v[:10] if v else ""


def classify(r):
    sec = r.get("SECONDARY_ENTITY_BUSINESS_NAME", "")
    emp = r.get("EMPLOYER_NAME", "")
    st = r.get("WORKSITE_STATE", "").upper()
    if STATE_EMPLOYER.search(emp):
        return "state_direct_hire"
    if not MI_GOV.search(sec):
        return None
    if UNIV.search(sec) or (OTHER_STATE.search(sec) and not re.search(r"michigan", sec, re.I)):
        return None
    if st not in ("MI", "MICHIGAN") and not re.search(r"state of mich|dtmb|knowledge services|michigan", sec, re.I):
        return None
    if MPHI.search(emp):
        return "mphi_nonprofit"
    if BIG_CONSULT.search(emp):
        return "large_consultancy"
    if re.search(r"deloitte|accenture", sec, re.I):
        return "sub_to_large_consultancy"
    if not re.search(r"michigan|dtmb|dtmp|mdhhs|mdot|\bmde\b", sec, re.I) and st not in ("MI", "MICHIGAN"):
        return "knowledge_services_unclear_state"
    return "staffing_vendor"


def main():
    out_dir, paths = sys.argv[1], sys.argv[2:]
    # "ws:<file>" = worksite-appendix hits; their Michigan worksite overrides the main record's first worksite
    ws_rows = {}
    for p in [p[3:] for p in paths if p.startswith("ws:")]:
        for r in csv.DictReader(open(p, encoding="utf-8")):
            if classify(dict(r, EMPLOYER_NAME="")):
                ws_rows.setdefault(r["CASE_NUMBER"], r)
    paths = [p for p in paths if not p.startswith("ws:")]
    latest = {}
    for p in paths:
        src = os.path.basename(p)
        for r in csv.DictReader(open(p, encoding="utf-8")):
            r["_src"] = src
            prev = latest.get(r["CASE_NUMBER"])
            if prev is None or (r.get("DECISION_DATE", "") or "") >= (prev.get("DECISION_DATE", "") or ""):
                latest[r["CASE_NUMBER"]] = r

    rows = []
    for r in latest.values():
        if r["CASE_NUMBER"] in ws_rows and not classify(r):
            w = ws_rows[r["CASE_NUMBER"]]
            for f in ("SECONDARY_ENTITY_BUSINESS_NAME", "WORKSITE_CITY", "WORKSITE_WORKERS",
                      "WAGE_RATE_OF_PAY_FROM", "WAGE_RATE_OF_PAY_TO", "WAGE_UNIT_OF_PAY",
                      "PREVAILING_WAGE", "PW_UNIT_OF_PAY", "PW_WAGE_LEVEL"):
                r[f] = w.get(f, r.get(f, ""))
            r["WORKSITE_STATE"] = "MI" if w["WORKSITE_STATE"].upper() == "MICHIGAN" else w["WORKSITE_STATE"]
            r["_src"] += "+worksites"
        cat = classify(r)
        if cat:
            r["_cat"] = cat
            rows.append(r)

    today = dt.date.today().isoformat()
    for r in rows:
        r["_active_today"] = "Yes" if r["CASE_STATUS"] == "Certified" and xl_date(r.get("END_DATE", "")) >= today else "No"
    cols = ["_cat", "_active_today", "_src", "CASE_NUMBER", "CASE_STATUS", "VISA_CLASS", "DECISION_DATE", "EMPLOYER_NAME",
            "JOB_TITLE", "SOC_TITLE", "TOTAL_WORKER_POSITIONS", "WORKSITE_WORKERS", "NEW_EMPLOYMENT",
            "CONTINUED_EMPLOYMENT", "CHANGE_EMPLOYER", "SECONDARY_ENTITY_BUSINESS_NAME", "WORKSITE_CITY",
            "WORKSITE_STATE", "BEGIN_DATE", "END_DATE", "WAGE_RATE_OF_PAY_FROM", "WAGE_RATE_OF_PAY_TO",
            "WAGE_UNIT_OF_PAY", "PREVAILING_WAGE", "PW_UNIT_OF_PAY", "PW_WAGE_LEVEL", "SOC_CODE",
            "EMPLOYER_CITY", "EMPLOYER_STATE", "H_1B_DEPENDENT", "WILLFUL_VIOLATOR"]
    rows.sort(key=lambda r: (r["_cat"], r.get("DECISION_DATE", "")))
    with open(os.path.join(out_dir, "michigan_state_placements.csv"), "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        w.writerow([c.lstrip("_") for c in cols])
        for r in rows:
            w.writerow([xl_date(r.get(c, "")) if c in ("DECISION_DATE", "BEGIN_DATE", "END_DATE") else r.get(c, "")
                        for c in cols])

    def workers(r):
        try:
            return int(float(r.get("WORKSITE_WORKERS") or r.get("TOTAL_WORKER_POSITIONS") or 1))
        except ValueError:
            return 1

    print("== certified LCAs / worker positions by category and source file")
    tab = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["CASE_STATUS"] == "Certified":
            k = (r["_cat"], r["_src"])
            tab[k][0] += 1
            tab[k][1] += workers(r)
    for k in sorted(tab):
        print(f"  {k[0]:20s} {k[1]:30s} LCAs={tab[k][0]:4d} workers={tab[k][1]:4d}")
    print("== status counts (all categories):", Counter(r["CASE_STATUS"] for r in rows))

    sv = [r for r in rows if r["_cat"] == "staffing_vendor" and r["CASE_STATUS"] == "Certified"]
    print(f"== staffing vendors: {len(sv)} certified LCAs, {sum(map(workers, sv))} positions, "
          f"{len({r['EMPLOYER_NAME'].strip().lower() for r in sv})} distinct employers")
    print("   top employers:", Counter(r["EMPLOYER_NAME"].strip() for r in sv).most_common(15))
    print("   visa classes:", Counter(r["VISA_CLASS"] for r in sv))
    print("   type: new=%d continued=%d change_employer=%d" % tuple(
        sum(1 for r in sv if (r.get(f) or "0") not in ("0", "", "0.0")) for f in
        ("NEW_EMPLOYMENT", "CONTINUED_EMPLOYMENT", "CHANGE_EMPLOYER")))
    print("   secondary entity mentions Knowledge Services:",
          [(r["EMPLOYER_NAME"], r["SECONDARY_ENTITY_BUSINESS_NAME"]) for r in rows
           if re.search("knowledge", r.get("SECONDARY_ENTITY_BUSINESS_NAME", ""), re.I)])
    # possible duplicate filings for the same position
    sig = Counter((r["EMPLOYER_NAME"].strip().lower(), r["JOB_TITLE"].strip().lower(),
                   r["WAGE_RATE_OF_PAY_FROM"], r["BEGIN_DATE"]) for r in sv)
    print("   possible duplicate filings (same employer/title/wage/start):", sum(n - 1 for n in sig.values() if n > 1))

    def fq(r):
        d = dt.date.fromisoformat(xl_date(r.get("DECISION_DATE", "")))
        y = d.year + (1 if d.month >= 10 else 0)
        return f"FY{y} Q{((d.month - 10) % 12) // 3 + 1}"
    print("   by fiscal quarter of decision:", sorted(Counter(map(fq, sv)).items()))

    active = [r for r in sv if xl_date(r.get("END_DATE", "")) >= today]
    started = [r for r in active if xl_date(r.get("BEGIN_DATE", "")) <= today]
    asig = {(r["EMPLOYER_NAME"].strip().lower(), r["JOB_TITLE"].strip().lower(),
             r["WAGE_RATE_OF_PAY_FROM"], r["BEGIN_DATE"]) for r in active}
    print(f"== active as of {today}: {len(active)} certified LCAs (end date not passed), "
          f"{len(started)} already begun, {len(asig)} after removing likely duplicates, "
          f"{len({r['EMPLOYER_NAME'].strip().lower() for r in active})} employers")
    print("   active by fiscal quarter of decision:", sorted(Counter(map(fq, active)).items()))
    print("   active type: new=%d continued=%d change_employer=%d" % tuple(
        sum(1 for r in active if (r.get(f) or "0") not in ("0", "", "0.0")) for f in
        ("NEW_EMPLOYMENT", "CONTINUED_EMPLOYMENT", "CHANGE_EMPLOYER")))
    print("   active top employers:", Counter(r["EMPLOYER_NAME"].strip() for r in active).most_common(10))


main()
