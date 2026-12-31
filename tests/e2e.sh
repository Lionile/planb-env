#!/bin/bash
# Whole path through verifiers with a stand-in model: the solver must score 1.0 and an idle model 0.0.
cd "$(dirname "$0")/.."; export FAKE_KEY=none
one() { .venv/bin/python tests/fake_server.py $1 $2 & local P=$!; sleep 3
  timeout 100 .venv/bin/vf-run planb -m fake -n 14 -c 4 --env.agent.harness.id null --env.agent.runtime.type subprocess --client.base-url http://127.0.0.1:$1/v1 --client.api-key-var FAKE_KEY -o outputs/e2e_$1 > outputs/e2e_$1.log 2>&1; kill $P
  .venv/bin/python - "outputs/e2e_$1" "${2:-solver}" <<'P'
import json, sys, pathlib
f = sorted(pathlib.Path(sys.argv[1]).rglob("traces.jsonl"), key=lambda p: p.stat().st_mtime)[-1]; r = []
def walk(x):
    if isinstance(x, dict):
        if "result" in x and "solved" in (x["result"] or {}): r.append(x["result"])
        else: [walk(v) for v in x.values()]
    elif isinstance(x, list): [walk(v) for v in x]
for l in f.read_text().splitlines(): walk(json.loads(l))
print(sys.argv[2], "episodes", len(r), "solved", sum(x["solved"] for x in r), "false claims", sum(x["false_claim"] for x in r))
want = 0 if "idle" in sys.argv[2] else 14
sys.exit(0 if len(r) == 14 and sum(x["solved"] for x in r) == want else "E2E FAILED")
P
}
mkdir -p outputs; one 8931 "" & a=$!; one 8932 --idle & b=$!; wait $a && wait $b && echo ok
