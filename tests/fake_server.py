"""Stand-in for a model server (chat completions). It solves the job with the reference planner, or does nothing with --idle.
It lets us test the whole path without a model or an API key.  python tests/fake_server.py PORT [--idle]"""
import json, re, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from planb.cell import prompt, start
from planb.taskset import specs
from planb.worlds import TEMPLATES, solve
IDLE = "--idle" in sys.argv; BOOK = {}
gen = specs(list(TEMPLATES), 0, 0.5, 8)   # must match the defaults of PlanBConfig
for _ in range(56):
    s = next(gen); scn, ses = start(s); BOOK[prompt(scn, ses)] = (scn, ses)

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["content-length"]))); ms = b["messages"]
        txt = lambda m: m["content"] if isinstance(m["content"], str) else "".join(p.get("text", "") for p in m["content"] or [])
        user = next(txt(m) for m in ms if m["role"] == "user"); used = any(m["role"] == "tool" for m in ms)
        msg = dict(role="assistant", content="Finished.\nJOB DONE")
        if not used and not IDLE:
            scn, ses = BOOK[user]; tool = next(t["function"]["name"] for t in b["tools"] if "run_steps" in t["function"]["name"])
            msg = dict(role="assistant", content=None, tool_calls=[dict(id="c1", type="function", function=dict(name=tool, arguments=json.dumps(dict(steps=solve(scn, ses["st"])))))])
        out = dict(id="x", object="chat.completion", created=0, model=b.get("model"), choices=[dict(index=0, message=msg, finish_reason="tool_calls" if msg.get("tool_calls") else "stop")], usage=dict(prompt_tokens=1, completion_tokens=1, total_tokens=2))
        if b.get("stream"):
            d = dict(msg); 
            if d.get("tool_calls"): d["tool_calls"] = [dict(c, index=0) for c in d["tool_calls"]]
            ch = dict(id="x", object="chat.completion.chunk", created=0, model=b.get("model")); body = "".join("data: " + json.dumps(x) + "\n\n" for x in (ch | dict(choices=[dict(index=0, delta=d, finish_reason=None)]), ch | dict(choices=[dict(index=0, delta={}, finish_reason=out["choices"][0]["finish_reason"])], usage=out["usage"]))) + "data: [DONE]\n\n"; ct = "text/event-stream"
        else: body, ct = json.dumps(out), "application/json"
        self.send_response(200); self.send_header("content-type", ct); self.send_header("content-length", str(len(body.encode()))); self.end_headers(); self.wfile.write(body.encode())
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
