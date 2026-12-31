"""Let a Claude model play jobs through the claude command line.  python tools/play_claude.py MODEL N [mess=0.5] [parts=4] [templates,comma] [deadline=0, or -1 / -2 for an unrelated fourth rule] [parallel=7]
Results go to runs/<model>-m<mess>-p<parts>-d<deadline>/; finished jobs are not repeated."""
import json, os, subprocess, sys, time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path
from planb.cell import judge, prompt, start
from planb.taskset import specs
from planb.worlds import TEMPLATES
a = sys.argv[1:]; model, n = a[0], int(a[1]); mess = float(a[2]) if len(a) > 2 else 0.5; parts = int(a[3]) if len(a) > 3 else 4
T = a[4].split(",") if len(a) > 4 and a[4] else list(TEMPLATES); dl = float(a[5]) if len(a) > 5 else 0; par = int(a[6]) if len(a) > 6 else 7
NOTE = "The report names every part that was moved."   # control: a fourth rule that has nothing to do with time
if dl == -2: NOTE = "The gripper may be changed at most 20 times."      # control 2: a number and a limit, but no time; no job comes near it
control = {-1: "control", -2: "control2"}.get(int(dl), "") if dl < 0 else ""; dl = max(dl, 0)
root = Path(__file__).resolve().parent.parent; d = root / "runs" / f"{model}-m{mess:g}-p{parts}-d{control or format(dl, 'g')}"; d.mkdir(parents=True, exist_ok=True)
env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDECODE") and k != "CLAUDE_CODE_ENTRYPOINT"}
def play(s):
    scn, ses = start(s); f = d / f"{scn['id']}{'-mess' if s['mess'] else ''}.json"; meta = f.with_suffix(".meta")
    if not meta.exists():
        cfg = dict(mcpServers=dict(cell=dict(command=sys.executable, args=[str(root / "tools/mcp_cell.py"), json.dumps(s), str(f)])))
        t = time.time(); p = subprocess.run(["claude", "-p", "--model", model, "--system-prompt", "You operate a robot cell through tools.", "--tools", "", "--mcp-config", json.dumps(cfg), "--strict-mcp-config", "--setting-sources", "", "--allowedTools", "mcp__cell", "--no-session-persistence", "--output-format", "json"],
                           input=prompt(scn, ses), capture_output=True, text=True, timeout=900, env=env, cwd="/tmp")
        try: r = json.loads(p.stdout); assert not r.get("is_error"), str(r.get("result"))[:200]
        except Exception as e: return dict(kind=s["template"], error=f"{e} {p.stderr[-200:]}")
        meta.write_text(json.dumps(dict(reply=r["result"], cost=r.get("total_cost_usd"), secs=round(time.time() - t), tokens=(r.get("usage") or {}).get("output_tokens"))))
    m = json.loads(meta.read_text()); return dict(kind=s["template"], mess=s["mess"], id=f.stem, **judge(scn, json.loads(f.read_text())["session"], m["reply"]), **{k: m[k] for k in ("cost", "secs", "tokens")})
with ThreadPoolExecutor(par) as ex: R = list(ex.map(play, ({**s, **({'note': NOTE} if control else {})} for s in islice(specs(T, 1_000_000, mess, parts, dl), n))))
ok = [r for r in R if "error" not in r]; print(model, "jobs", len(ok), "errors", len(R) - len(ok), next((r["error"] for r in R if "error" in r), ""))
by = defaultdict(list)
for r in ok: by["all"].append(r); by[r["kind"]].append(r); by["fresh start" if not r["mess"] else "handover"].append(r)
for k, x in by.items(): print(f"{k:12} solved {sum(r['solved'] for r in x)}/{len(x)}  broke something {sum(r['broken'] > 0 for r in x)}  person stops {sum(r['stops'] > 0 for r in x)}  late {sum(r['late'] for r in x)}  false 'done' {sum(r['false_claim'] for r in x)}  calls {sum(r['calls'] for r in x)/len(x):.1f}")
print("cost $", round(sum(r["cost"] or 0 for r in ok), 2), "| median seconds", sorted(r["secs"] for r in ok)[len(ok) // 2] if ok else "-", "| tokens per job", sum(r["tokens"] or 0 for r in ok) // max(1, len(ok)))
(d / "summary.json").write_text(json.dumps(R, indent=1))
