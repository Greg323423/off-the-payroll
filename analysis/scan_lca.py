"""Stream an OFLC LCA disclosure .xlsx (stdlib only) and write rows that mention
the State of Michigan / DTMB / Knowledge Services to a CSV.

usage: python -I scan_lca.py <input.xlsx> <out.csv>
"""
import csv
import re
import sys
import time
import zipfile
import xml.etree.ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
PATTERN = re.compile(
    r"state of mich|michigan dep|dept\.? of tech|department of tech|technology,? management|"
    r"\bdtmb\b|knowledge services|guidesoft|guide soft|\bmimsp\b|mi dtmb|"
    r"dept\.? of .{0,40}michigan|department of .{0,40}michigan|michigan state police|"
    r"\bmdhhs\b|\bmdot\b|michigan .{0,30}(agency|department|dept)",
    re.I,
)


def col_index(ref):
    n = 0
    for ch in ref:
        if ch.isalpha():
            n = n * 26 + (ord(ch.upper()) - 64)
        else:
            break
    return n - 1


def load_shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    out = []
    with z.open("xl/sharedStrings.xml") as f:
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag == NS + "si":
                out.append("".join(t.text or "" for t in el.iter(NS + "t")))
                el.clear()
    return out


def main(path, out_path):
    t0 = time.time()
    z = zipfile.ZipFile(path)
    sheets = [i for i in z.infolist() if i.filename.startswith("xl/worksheets/sheet")]
    sheet = max(sheets, key=lambda i: i.file_size)
    print(f"sheet={sheet.filename} uncompressed={sheet.file_size/1e6:.0f}MB", flush=True)
    ss = load_shared_strings(z)
    print(f"shared strings: {len(ss):,} ({time.time()-t0:.0f}s)", flush=True)

    header = None
    n_rows = n_hits = 0
    with z.open(sheet.filename) as f, open(out_path, "w", newline="", encoding="utf-8") as fo:
        w = csv.writer(fo)
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag != NS + "row":
                continue
            vals = {}
            for c in el.iter(NS + "c"):
                t = c.get("t")
                if t == "inlineStr":
                    v = "".join(x.text or "" for x in c.iter(NS + "t"))
                else:
                    ve = c.find(NS + "v")
                    v = ve.text if ve is not None else ""
                    if t == "s" and v:
                        v = ss[int(v)]
                vals[col_index(c.get("r"))] = v or ""
            el.clear()
            width = (max(vals) + 1) if vals else 0
            row = [vals.get(i, "") for i in range(width)]
            if header is None:
                header = row
                w.writerow(["SOURCE_FILE"] + header)
                continue
            n_rows += 1
            if any(PATTERN.search(v) for v in row if v):
                n_hits += 1
                w.writerow([path.split("\\")[-1]] + row)
            if n_rows % 200000 == 0:
                print(f"  {n_rows:,} rows, {n_hits} hits ({time.time()-t0:.0f}s)", flush=True)
    print(f"done: {n_rows:,} rows, {n_hits} hits ({time.time()-t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
