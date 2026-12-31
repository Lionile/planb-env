"""Deterministic robot workcell. A Python port of the engine of the Plan B game; tests/test_parity.py checks it against the original.

Not a rigid-body engine: each step is checked against simple mechanics (friction, payload, reach, clearance, seal),
so every failure has one known cause. All state is plain dicts and lists, so it can be saved as JSON."""
import copy, math

G = 9.81
SPEEDS = {"slow": 0.25, "normal": 0.6, "fast": 1.2}   # m/s
ACCEL = {"slow": 0.5, "normal": 2.0, "fast": 6.0}     # m/s2, felt by a held part
NEIGHBOUR_GAP = 0.11
VISION_ERROR_MM = 0.5
CLEAR_WINDOW = 14
ACTIONS = {
    "inspect": {"object": "object"}, "pick": {"object": "object", "force": "force", "approach": ["top", "side"]},
    "place": {"target": "place", "speed": "speed"}, "insert": {"target": "fixture", "speed": "speed", "align": ["vision", "touch"]},
    "fasten": {"target": "fixture"}, "wipe": {"object": "object"}, "change_tool": {"tool": "tool"}, "drive_to": {"target": "dock"}, "wait_clear": {},
}
ROBOTS = {
    "gripper_arm": dict(kind="parallel gripper arm", reach=1.0, payload=3.0, tools=["gripper"], startTool="gripper", maxWidth=0.09, maxForce=80, mobile=False),
    "suction_arm": dict(kind="suction arm", reach=1.0, payload=6.0, tools=["suction"], startTool="suction", maxWidth=math.inf, maxForce=90, mobile=False),
    "multi_arm": dict(kind="arm with tool changer", reach=1.0, payload=4.0, tools=["gripper", "suction", "driver"], startTool="gripper", maxWidth=0.09, maxForce=80, mobile=False),
    "mobile_arm": dict(kind="mobile gripper arm", reach=0.7, payload=2.5, tools=["gripper"], startTool="gripper", maxWidth=0.09, maxForce=60, mobile=True),
}


class Rng:
    """mulberry32, identical to the JavaScript version."""
    def __init__(self, seed): self.a = int(seed) & 0xFFFFFFFF
    def __call__(self):
        M = 0xFFFFFFFF
        self.a = t = (self.a + 0x6D2B79F5) & M
        t = ((t ^ (t >> 15)) * (t | 1)) & M
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & M)) & M
        return ((t ^ (t >> 14)) & M) / 4294967296
    def range(self, lo, hi): return lo + (hi - lo) * self()
    def pick(self, xs): return xs[int(self() * len(xs))]
    def shuffle(self, xs):
        for k in range(len(xs) - 1, 0, -1):
            j = int(self() * (k + 1)); xs[k], xs[j] = xs[j], xs[k]
        return xs


def mu(o): return o["mu"] * (0.35 if o["oily"] else 1)
def dist(a, b): return math.hypot(a["x"] - b["x"], a["y"] - b["y"])
def needed_force(o, tool, a=0.0): return o["mass"] * (G + a) if tool == "suction" else o["mass"] * (G + a) / (2 * mu(o))


def init_state(scn):
    return copy.deepcopy(dict(t=0, tool=ROBOTS[scn["robot"]]["startTool"], held=None, base=scn["base"], objects=scn["objects"], places=scn["places"],
                              docks=scn.get("docks") or {}, person=scn.get("person") or [], fastened={}, known={}))


def object_pos(st, i):
    o = st["objects"][i]
    if o["on"] in st["places"]: return st["places"][o["on"]]
    if o["on"] in st["objects"]: return object_pos(st, o["on"])
    return o


def on_top_of(st, i): return next((k for k, o in st["objects"].items() if o["on"] == i), None)
def occupants(st, place): return [k for k, o in st["objects"].items() if o["on"] == place]


def goal_item_met(st, g):
    if g["type"] == "fastened": return bool(st["fastened"].get(g["place"]))
    o = st["objects"][g["object"]]
    return o["on"] == g["place"] and not o.get("broken") and not (g.get("clean") and o["oily"])


def goal_met(st, goal): return all(goal_item_met(st, g) for g in goal)


def duration(st, act):
    near = lambda p: 1.2 + dist(st["base"], p) / SPEEDS[act.get("speed", "normal")]
    match act["type"]:
        case "inspect": return 2
        case "pick": return 2 + dist(st["base"], object_pos(st, act["object"])) / SPEEDS["normal"]
        case "place": return near(st["places"][act["target"]])
        case "insert": return near(st["places"][act["target"]]) + (5 if act["align"] == "touch" else 1.5)
        case "fasten": return 6
        case "wipe": return 4
        case "change_tool": return 5
        case "drive_to": return 2 + dist(st["base"], st["docks"][act["target"]]) / 0.5
    return 0


def _valid(st, kind, v):
    if isinstance(kind, list): return isinstance(v, str) and v in kind
    if kind == "force": return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0
    if not isinstance(v, str): return False
    return {"object": v in st["objects"], "place": v in st["places"] and st["places"][v]["kind"] != "fixture",
            "fixture": v in st["places"] and st["places"][v]["kind"] == "fixture", "dock": v in st["docks"], "tool": True, "speed": v in SPEEDS}[kind]


def apply(st, robot, act, seen):
    """Run one step on `st` (changed in place). Returns None when it worked, else (cause, symptom). `seen` collects inspection results."""
    def name(i):
        x = st["objects"].get(i) or st["places"].get(i) if isinstance(i, str) else None
        return "the " + x["label"] if x else str(i)
    typ = act.get("type"); spec = ACTIONS.get(typ) if isinstance(typ, str) else None
    if spec is None: return "PRECONDITION", f"Unknown action {typ}."
    for arg, kind in spec.items():
        v = act.get(arg)
        if not _valid(st, kind, v): return "PRECONDITION", f'"{typ}" cannot be used with {arg} = {"nothing" if v is None else name(v)}.'
    if typ == "wait_clear":
        for a, b in st["person"]:
            if a < st["t"] + CLEAR_WINDOW and b > st["t"]: st["t"] = b + 0.1
        return None
    d = duration(st, act)
    hit = next((p for p in st["person"] if p[0] < st["t"] + d and p[1] > st["t"]), None)
    if hit:
        st["t"] = max(st["t"], hit[0])
        return "PERSON_IN_CELL", "Emergency stop: the light curtain was broken while the arm was moving."
    st["t"] += d
    in_reach = lambda p: dist(st["base"], p) <= robot["reach"] + 1e-9
    held = st["held"] and st["objects"][st["held"]["id"]]
    short = lambda i: ("OUT_OF_REACH", f"The arm stretched out fully and stopped short of {name(i)}.")

    if typ == "inspect":
        i = act["object"]; o = st["objects"][i]
        if not in_reach(object_pos(st, i)): return short(i)
        st["known"][i] = r = dict(mass=o["mass"], surface="oily" if o["oily"] else "slippery" if mu(o) < 0.3 else "normal", mu=round(mu(o), 2), crush=o["crush"], porous=bool(o["porous"]))
        seen[i] = dict(r); return None
    if typ == "wipe":
        i = act["object"]; o = st["objects"][i]
        if st["held"]: return "PRECONDITION", "The hand was full, so it could not hold the cloth."
        if not in_reach(object_pos(st, i)): return short(i)
        if on_top_of(st, i): return "BLOCKED", f"The cloth hit {name(on_top_of(st, i))}."
        o["oily"] = False
        if i in st["known"]: st["known"][i].update(surface="slippery" if mu(o) < 0.3 else "normal", mu=round(mu(o), 2))
        return None
    if typ == "change_tool":
        if st["held"]: return "PRECONDITION", "The tool changer refused: the hand was still holding a part."
        if act["tool"] not in robot["tools"]: return "WRONG_TOOL", f"There is no {act['tool']} on this robot."
        st["tool"] = act["tool"]; return None
    if typ == "drive_to":
        if not robot["mobile"]: return "PRECONDITION", "This robot is bolted to the floor."
        st["base"] = {**st["docks"][act["target"]], "dock": act["target"]}; return None
    if typ == "pick":
        i = act["object"]; o = st["objects"][i]; pos = object_pos(st, i); on = st["places"].get(o["on"])
        if st["tool"] == "driver": return "WRONG_TOOL", f"The screwdriver tapped {name(i)} and nothing happened."
        if st["held"]: return "PRECONDITION", f"The hand was already holding {name(st['held']['id'])}."
        if o.get("broken"): return "PRECONDITION", f"{name(i)} is broken and cannot be used."
        if on and on["kind"] == "fixture": return "PRECONDITION", f"{name(i)} is already fitted."
        if not in_reach(pos): return short(i)
        top = on_top_of(st, i)
        if top: return "BLOCKED", f"The hand bumped into {name(top)} on the way to {name(i)}."
        if act["approach"] == "side":
            wall = bool(on) and on["kind"] == "bin"
            n = next((k for k, q in st["objects"].items() if k != i and not q.get("broken") and q["on"] != i and dist(object_pos(st, k), pos) < NEIGHBOUR_GAP and o["on"] != k), None)
            if wall or n: return "BLOCKED", f"The hand bumped into {'the wall of the bin' if wall else name(n)} on the way to {name(i)}."
        if st["tool"] == "gripper" and (o["depth"] if act["approach"] == "side" else o["width"]) > robot["maxWidth"]: return "TOO_WIDE", f"The fingers came down on the edges of {name(i)}."
        if st["tool"] == "suction" and (o["porous"] or o["oily"] or o["round"]): return "SEAL_LOSS", f"The vacuum gauge never rose on {name(i)}."
        F = min(act["force"], robot["maxForce"])
        if F > o["crush"]:
            o["broken"] = True; return "CRUSH", f"There was a crack, and {name(i)} is in pieces."
        if o["mass"] > robot["payload"]: return "OVERLOAD", f"The motors stalled and {name(i)} did not leave the table."
        if F < needed_force(o, st["tool"]): return "GRASP_SLIP", f"{name(i)} stayed on the table while the hand went up."
        o.update(on=None, x=pos["x"], y=pos["y"]); st["held"] = dict(id=i, force=F); return None
    if typ in ("place", "insert"):
        tg = act["target"]; p = st["places"][tg]
        if not held: return "PRECONDITION", "The arm went through the motion with an empty hand."
        i = st["held"]["id"]
        if not in_reach(p): return short(tg)
        if st["held"]["force"] < needed_force(held, st["tool"], ACCEL[act["speed"]]):
            held.update(on=None, x=held["x"] + (p["x"] - held["x"]) * 0.5, y=held["y"] + (p["y"] - held["y"]) * 0.5, broken=held["crush"] < 30)
            st["held"] = None; return "MOTION_SLIP", f"{name(i)} flew out of the hand halfway to {name(tg)}."
        if len(occupants(st, tg)) >= p.get("capacity", 1): return "OCCUPIED", f"{name(tg)} already had something in it."
        if typ == "insert":
            if p.get("accepts") and i not in p["accepts"]: return "PRECONDITION", f"{name(i)} does not belong in {name(tg)}."
            for q in p.get("after") or []:
                if not occupants(st, q): return "PRECONDITION", f"{name(tg)} is not ready: {name(q)} is still empty."
            c = p["clearance"]
            if not ((c >= 0.05 and (act["speed"] == "slow" or c >= 0.3)) if act["align"] == "touch" else c >= 2 * VISION_ERROR_MM):
                return "MISALIGNED", f"{name(i)} jammed on the edge of {name(tg)}. The hand is still holding it."
        held["on"] = tg; st["held"] = None; return None
    if typ == "fasten":
        tg = act["target"]
        if st["tool"] != "driver": return "WRONG_TOOL", f"The {st['tool']} pressed on the screws and nothing turned."
        if not in_reach(st["places"][tg]): return short(tg)
        if not occupants(st, tg): return "PRECONDITION", f"The screws of {name(tg)} went into an empty hole."
        st["fastened"][tg] = True; return None


def run(scn, plan, state=None):
    """Run steps until one fails. Returns dict(ok=steps that worked, failure=None or dict, seen, state). The input state is not changed."""
    st = copy.deepcopy(state) if state else init_state(scn); robot = ROBOTS[scn["robot"]]; seen = {}; failure = None; ok = 0
    for i, act in enumerate(plan):
        f = apply(st, robot, act, seen)
        if f:
            failure = dict(step=i, code=f[0], symptom=f[1][0].upper() + f[1][1:]); break
        ok += 1
    return dict(ok=ok, failure=failure, seen=seen, state=st)
