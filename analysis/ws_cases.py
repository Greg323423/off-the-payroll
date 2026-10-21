"""List worksite-file hits that point at Michigan state government and are not
already in the main-file hits. usage: python -I ws_cases.py <ws_hits.csv> <main_hits.csv> <out_cases.txt>"""
import csv
import re
import sys

STATE = re.compile(r"state of mich|michigan|dtmb|knowledge services|mdhhs|mdot", re.I)
UNIV = re.compile(r"universit|college|school|hospital|health system", re.I)

main_cases = {r["CASE_NUMBER"] for p in sys.argv[2].split(",") for r in csv.DictReader(open(p, encoding="utf-8"))}
new = {}
for r in csv.DictReader(open(sys.argv[1], encoding="utf-8")):
    name = r["SECONDARY_ENTITY_BUSINESS_NAME"]
    if not STATE.search(name) or UNIV.search(name):
        continue
    if r["WORKSITE_STATE"].upper() not in ("MI", "MICHIGAN", "") and not re.search(r"state of mich|dtmb|knowledge", name, re.I):
        continue
    if r["CASE_NUMBER"] not in main_cases:
        new.setdefault(r["CASE_NUMBER"], []).append(f'{name[:50]} | {r["WORKSITE_CITY"]} {r["WORKSITE_STATE"]} | workers={r["WORKSITE_WORKERS"]}')
for c, v in new.items():
    print(c, "|", " ;; ".join(v))
print(f"{len(new)} extra cases", file=sys.stderr)
open(sys.argv[3], "w").write("\n".join(new))
