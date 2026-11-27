"""Generate docs/FEATURES.md and docs/features.csv from docs/features/*.txt.
Fails on duplicate feature names within a category or malformed lines."""
import csv, glob, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
STATUS = {"C": "Complete", "P": "Partially complete", "L": "Planned", "U": "Unsupported"}
VERSION = {"C": "1.0", "P": "1.0", "L": "1.1+", "U": "—"}
rows, cat, seen = [], None, set()
for path in sorted(glob.glob(os.path.join(HERE, "*.txt"))):
    for n, ln in enumerate(open(path, encoding="utf8"), 1):
        ln = ln.strip()
        if not ln or ln.startswith("# "):
            continue
        if ln.startswith("## "):
            cat = ln[3:].strip(); continue
        parts = [p.strip() for p in ln.split("|")]
        if len(parts) != 4 or parts[2] not in STATUS:
            sys.exit("%s:%d malformed: %s" % (path, n, ln))
        key = (cat, parts[0].lower())
        if key in seen:
            sys.exit("%s:%d duplicate: %s" % (path, n, parts[0]))
        seen.add(key)
        rows.append((cat,) + tuple(parts))
out = os.path.dirname(HERE)
with open(os.path.join(out, "features.csv"), "w", newline="", encoding="utf8") as f:
    w = csv.writer(f)
    w.writerow(["ID", "Category", "Name", "Description", "Status", "Version", "Hardware requirements"])
    for i, (c, name, desc, st, hw) in enumerate(rows, 1):
        w.writerow(["MOS-%04d" % i, c, name, desc, STATUS[st], VERSION[st], hw])
counts = {k: sum(1 for r in rows if r[3] == k) for k in STATUS}
cats = []
for r in rows:
    if r[0] not in cats: cats.append(r[0])
md = ["# MicroOS feature inventory", "",
      "Generated from `docs/features/*.txt` by `docs/features/generate.py` (also as `docs/features.csv`).", "",
      "**Status meanings.** *Complete*: implemented in MOS 1.0 and exercised in the simulator / emulated image tests. "
      "*Partially complete*: works with stated limits. *Planned*: not implemented. *Unsupported*: not possible or "
      "out of scope on this hardware. **No feature has been validated on a physical Raspberry Pi Zero 2 W yet** — "
      "hardware validation is tracked in [testing.md](testing.md).", "",
      "| Status | Count |", "|---|---|"] + ["| %s | %d |" % (STATUS[k], counts[k]) for k in STATUS] + \
     ["| **Total** | **%d** |" % len(rows), "", "## Categories", ""] + \
     ["- [%s](#%s) (%d)" % (c, c.lower().replace(" ", "-").replace("/", "").replace(".", ""), sum(1 for r in rows if r[0] == c)) for c in cats] + [""]
i = 0
for c in cats:
    md += ["## " + c, "", "| ID | Name | Description | Status | Version | Hardware |", "|---|---|---|---|---|---|"]
    for r in rows:
        if r[0] != c: continue
        i = rows.index(r) + 1
        md.append("| MOS-%04d | %s | %s | %s | %s | %s |" % (i, r[1], r[2], STATUS[r[3]], VERSION[r[3]], r[4]))
    md.append("")
open(os.path.join(out, "FEATURES.md"), "w", encoding="utf8").write("\n".join(md))
print("features:", len(rows), counts)
