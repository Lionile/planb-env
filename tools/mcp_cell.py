"""The same run_steps tool as a plain MCP stdio server, so Claude Code can play a job.  python mcp_cell.py SPEC_JSON OUT.json"""
import json, sys
from planb.cell import Step, run_steps, start
spec, out = json.loads(sys.argv[1]), sys.argv[2]; scn, ses = start(spec); log = []
sch = Step.model_json_schema(); TOOL = dict(name="run_steps", description="Carry out a list of steps in order. Stops at the first step that fails. Returns what happened and the cell as it is now.", inputSchema=dict(type="object", properties=dict(steps=dict(type="array", items=sch)), required=["steps"]))
def save(): json.dump(dict(spec=spec, session=ses, log=log), open(out, "w"))
save()
for line in sys.stdin:
    m = json.loads(line)
    if "id" not in m: continue
    p = m.get("params") or {}; r = {}
    if m["method"] == "initialize": r = dict(protocolVersion=p.get("protocolVersion", "2025-06-18"), capabilities=dict(tools={}), serverInfo=dict(name="cell", version="1"))
    elif m["method"] == "tools/list": r = dict(tools=[TOOL])
    elif m["method"] == "tools/call":
        try: steps = [Step(**s) for s in p["arguments"]["steps"]]; ses, text = run_steps(scn, ses, steps); log.append([p["arguments"]["steps"], text]); save(); r = dict(content=[dict(type="text", text=text)])
        except Exception as e: r = dict(content=[dict(type="text", text=f"Invalid steps: {str(e)[:500]}")], isError=True)
    sys.stdout.write(json.dumps(dict(jsonrpc="2.0", id=m["id"], result=r)) + "\n"); sys.stdout.flush()
