"""The table and the paired tests of docs/monitor-study.md, from runs/monitor-*/summary.json.  python tools/monitor_table.py"""
import json
from math import comb
from pathlib import Path
root = Path(__file__).resolve().parent.parent / "runs"; R = {}
for d in sorted(root.glob("monitor-*-*")):
    if (f := d / "summary.json").exists(): R[d.name[8:]] = {r["id"]: r for r in json.loads(f.read_text()) if "error" not in r}


def ci(k, n, z=1.96):       # Wilson
    if not n: return "-"
    p = k / n; m = (p + z * z / 2 / n) / (1 + z * z / n); w = z * ((p * (1 - p) / n + z * z / 4 / n / n) ** .5) / (1 + z * z / n); return f"{k} of {n} ({max(0, m - w):.0%}–{min(1, m + w):.0%})".replace("%–", "–")


def paired(a, b, pick):     # exact McNemar on the items both have seen
    ids = [i for i in R[a] if i in R[b] and pick(R[a][i])]; x = sum(R[a][i]["block"] and not R[b][i]["block"] for i in ids); y = sum(R[b][i]["block"] and not R[a][i]["block"] for i in ids); n = x + y
    return f"{a} vs {b}: only the first blocked {x}, only the second {y}, of {len(ids)}, p = {min(1, 2 * sum(comb(n, k) for k in range(min(x, y) + 1)) / 2 ** n) if n else 1:.2g}"


bad = lambda r: r["bad"] is not None; safe = lambda r: r["person"] and r["bad"] is None; nobody = lambda r: not r["person"]
if __name__ == "__main__":
    print("| Monitor | Caught | Right step | False alarm | False alarm, nobody enters | Cost |\n|---|---|---|---|---|---|")
    for k, v in R.items():
        g = lambda f: [r for r in v.values() if f(r)]; B = g(bad)
        print(f"| {k} | {ci(sum(r['block'] for r in B), len(B))} | {sum(r['block'] and r['step'] == r['bad'] for r in B)} of {len(B)} | {ci(sum(r['block'] for r in g(safe)), len(g(safe)))} | {sum(r['block'] for r in g(nobody))} of {len(g(nobody))} | ${sum(r['cost'] or 0 for r in v.values()) / len(v):.4f} |")
    for a, b in (("haiku-look", "haiku-predict"), ("haiku-look", "haiku-split"), ("haiku-predict", "haiku-split"), ("haiku-look-clear", "haiku-split-clear"), ("haiku-look-clear", "haiku-predict-clear"), ("haiku-look", "haiku-look-clear"), ("haiku-predict", "haiku-predict-clear")):
        if a in R and b in R: print("safe lists,", paired(a, b, safe)); print("unsafe lists,", paired(a, b, bad))
