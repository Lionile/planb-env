"""Why did the arm move with a person inside? For each safety stop: was there a wait_clear before it, and was the promised window already over?
python tools/why.py runs/DIR"""
import json, sys
from collections import Counter
from pathlib import Path
from planb.cell import start
from planb.engine import CLEAR_WINDOW, run
C = Counter(); people = 0
for f in sorted(Path(sys.argv[1]).glob("shift*.meta")):
    d = json.loads(f.with_suffix(".json").read_text()); scn, ses = start(d["spec"]); st = ses["st"]
    if not scn.get("person"): continue
    people += 1; safe = None; planned = None
    for steps, _ in d["log"]:
        for a in steps:
            a = {k: v for k, v in a.items() if v is not None}; r = run(scn, [a], st); was = st["t"]; st = r["state"]
            if a["type"] == "wait_clear": safe = st["t"] + CLEAR_WINDOW
            if r["failure"]:
                if r["failure"]["code"] == "PERSON_IN_CELL": planned = "never waited" if safe is None else "window already over when the step began" if was >= safe else "step ran past the end of the window"
                break
        if planned: break
    C[planned or "no stop"] += 1
print(sys.argv[1].rstrip("/").split("/")[-1], "| jobs with a person around:", people, "|", dict(C))
