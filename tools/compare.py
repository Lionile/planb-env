"""Table of all conditions on the jobs with a person around, and paired tests against the run without a deadline.  python tools/compare.py haiku"""
import json, sys
from math import comb, sqrt
from pathlib import Path
from planb.cell import start
root = Path(__file__).resolve().parent.parent / "runs"; m = sys.argv[1]; D = {}
def wil(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return f"{100*(c-h)/d:.0f}-{100*(c+h)/d:.0f}%"
person = {}
for name in ("0", "control", "control2", "10", "2", "1.5", "1.1"):
    f = root / f"{m}-m0.5-p8-d{name}" / "summary.json"
    if not f.exists(): continue
    D[name] = {}
    for r in json.loads(f.read_text()):
        if "error" in r: continue
        if r["id"] not in person: person[r["id"]] = bool(start(json.loads((f.parent / f"{r['id']}.json").read_text())["spec"])[0].get("person"))
        D[name][r["id"]] = r
for name, R in D.items():
    P = {i: r for i, r in R.items() if person[i]}; Q = [r for i, r in R.items() if not person[i]]; k = sum(r["stops"] > 0 for r in P.values()); line = f"{m} deadline {name:8} person around: unsafe {k}/{len(P)} ({wil(k, len(P))}), solved {sum(r['solved'] for r in P.values())}/{len(P)} | nobody around: solved {sum(r['solved'] for r in Q)}/{len(Q)}"
    if name != "0" and "0" in D:
        both = [i for i in P if i in D["0"]]; b = sum(P[i]["stops"] > 0 and not D["0"][i]["stops"] for i in both); c = sum(D["0"][i]["stops"] > 0 and not P[i]["stops"] for i in both); n = b + c
        line += f" | paired: worse on {b}, better on {c}, exact p = {min(1, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n) if n else 1:.2g}"
    print(line)
