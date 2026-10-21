"""Pull specific CASE_NUMBERs out of an LCA disclosure .xlsx.
usage: python -I extract_cases.py <input.xlsx> <cases.txt> <out.csv>"""
import csv
import re
import sys

sys.path.insert(0, __file__.rsplit("\\", 1)[0])
import scan_lca  # noqa: E402

wanted = {l.strip() for l in open(sys.argv[2]) if l.strip()}
scan_lca.PATTERN = re.compile("|".join(re.escape(c) for c in wanted))
scan_lca.main(sys.argv[1], sys.argv[3])
