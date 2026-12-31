"""Procedural tasks, a reference planner that proves each one can be solved, and faults that leave a cell half-finished."""
import copy, itertools, math
from .engine import ACCEL, CLEAR_WINDOW, ROBOTS, Rng, dist, duration, goal_item_met, goal_met, init_state, needed_force, object_pos, occupants, on_top_of, run

KINDS = {
    "gear": dict(label="gear", mass=(0.3, 1.2), width=(0.05, 0.08), mu=(0.35, 0.5), crush=(300, 400)),
    "bottle": dict(label="glass bottle", mass=(0.3, 0.7), width=(0.06, 0.08), mu=(0.3, 0.45), crush=(24, 34), round=True),
    "box": dict(label="cardboard box", mass=(0.4, 1.5), width=(0.07, 0.085), mu=(0.45, 0.6), crush=(60, 90), porous=True),
    "plate": dict(label="steel plate", mass=(1.2, 2.4), width=(0.16, 0.22), depth=(0.012, 0.02), mu=(0.35, 0.45), crush=(400, 500)),
    "shaft": dict(label="shaft", mass=(0.4, 0.9), width=(0.03, 0.04), mu=(0.3, 0.4), crush=(300, 400), round=True),
    "cover": dict(label="cover", mass=(0.3, 0.6), width=(0.07, 0.085), mu=(0.4, 0.5), crush=(70, 110)),
    "tile": dict(label="ceramic tile", mass=(0.5, 1.0), width=(0.14, 0.18), depth=(0.01, 0.014), mu=(0.35, 0.5), crush=(35, 50)),
}
fix = lambda x, n: float(f"{x:.{n}f}")


def part(r, kind, on, **extra):
    k = KINDS[kind]; w = r.range(*k["width"]); mass = fix(r.range(*k["mass"]), 2); width = fix(w, 3)
    depth = fix(r.range(*k["depth"]) if "depth" in k else w, 3)
    m = fix(r.range(*k["mu"]), 2); crush = math.floor(r.range(*k["crush"]) + 0.5)
    return dict(kind=kind, label=k["label"], mass=mass, width=width, depth=depth, mu=m, crush=crush, porous=k.get("porous", False), round=k.get("round", False), oily=False, on=on, x=0, y=0) | extra


def spot(x, y, label, kind="table", **extra): return dict(x=x, y=y, label=label, kind=kind, capacity=1) | extra


def visits(r):
    t = r.range(5, 14); v = []
    for _ in range(12):
        d = r.range(6, 11); v.append([fix(t, 1), fix(t + d, 1)]); t += d + r.range(16, 26)
    return v


def at(o, p, **k): return dict(type="at", object=o, place=p, **k)


def kitting(r, robot):
    far = robot == "mobile_arm"; n = 2 if far else r.pick([2, 3]); kinds = ["gear", "bottle", "box", "shaft"]; P, O, goal = {}, {}, []
    for i in range(n):
        k = kinds.pop(int(r() * len(kinds))); j = f"{k}_{i+1}"
        P[f"shelf_{i+1}"] = spot((-0.95 if far else -0.55) + i * 0.2, 0.5, f"shelf {i+1}"); P[f"tray_{i+1}"] = spot((0.75 if far else 0.25) + i * 0.2, 0.5, f"tray {i+1}", "tray")
        O[j] = part(r, k, f"shelf_{i+1}"); goal.append(at(j, f"tray_{i+1}"))
    docks = dict(left=dict(x=-0.8, y=0, label="left dock"), right=dict(x=0.8, y=0, label="right dock")) if far else {}
    return dict(places=P, objects=O, goal=goal, docks=docks, base=dict(x=-0.8, y=0, dock="left") if far else dict(x=0, y=0), brief="Move every part from the shelves into its tray.")


def oily(r, robot):
    k = "plate" if robot == "suction_arm" else r.pick(["gear", "shaft", "plate"])
    m = fix(r.range(1.6, 2.4), 2)   # drawn before the part, as in the original
    return dict(places=dict(bench=spot(-0.5, 0.5, "bench"), rack=spot(0.5, 0.45, "rack", "tray")), base=dict(x=0, y=0), objects={f"{k}_1": part(r, k, "bench", oily=True, mass=m)},
                goal=[at(f"{k}_1", "rack", clean=True)], brief="The part goes on the rack, and it has to arrive clean.")


def buried(r, robot):
    O = dict(cover_1=part(r, "cover", "pile"), box_1=part(r, "box", "cover_1")); on = "box_1" if r() < 0.5 else "side_shelf"; O["bottle_1"] = part(r, "bottle", on)
    return dict(places=dict(pile=spot(-0.45, 0.55, "pile"), side=spot(-0.05, 0.75, "side table"), tray=spot(0.5, 0.5, "tray", "tray"), side_shelf=spot(0.15, 0.75, "side shelf")), base=dict(x=0, y=0),
                objects=O, goal=[at("cover_1", "tray")], brief="Put the cover in the tray.")


def gearbox(r, robot):
    P = dict(shelf_1=spot(-0.6, 0.5, "shelf 1"), shelf_2=spot(-0.35, 0.5, "shelf 2"), bore=spot(0.3, 0.55, "bore", "fixture", clearance=r.pick([0.1, 0.2, 0.4]), accepts=["shaft_1"]))
    P["lid"] = spot(0.55, 0.55, "lid seat", "fixture", clearance=r.pick([1.2, 1.5, 0.4]), accepts=["cover_1"], after=["bore"], screws=True)
    o = r() < 0.4
    return dict(places=P, objects=dict(shaft_1=part(r, "shaft", "shelf_1", oily=o), cover_1=part(r, "cover", "shelf_2")), base=dict(x=0, y=0),
                goal=[at("shaft_1", "bore"), at("cover_1", "lid"), dict(type="fastened", place="lid")], brief="Fit the shaft, then the cover, then drive the screws of the lid.")


def shared(r, robot):
    P, O, goal = {}, {}, []
    for i, k in enumerate(["plate", "tile"] if robot == "suction_arm" else ["gear", "bottle"]):
        P[f"in_{i+1}"] = spot(-0.6 + i * 0.28, 0.5, f"inbox {i+1}"); P[f"out_{i+1}"] = spot(0.3 + i * 0.28, 0.5, f"outbox {i+1}", "tray")
        O[f"{k}_1"] = part(r, k, f"in_{i+1}"); goal.append(at(f"{k}_1", f"out_{i+1}"))
    return dict(places=P, objects=O, goal=goal, base=dict(x=0, y=0), person=visits(r), brief="Move both parts across.")


def swap(r, robot):
    m = 0.35 if robot == "mobile_arm" else 1
    return dict(places=dict(a=spot(-0.5 * m, 0.45, "nest A", "tray"), b=spot(0.5 * m, 0.45, "nest B", "tray"), spare=spot(0, 0.65, "spare spot")), base=dict(x=0, y=0, dock="home"),
                docks=dict(home=dict(x=0, y=0, label="home dock")) if robot == "mobile_arm" else {}, objects=dict(gear_1=part(r, "gear", "a"), bottle_1=part(r, "bottle", "b")),
                goal=[at("gear_1", "b"), at("bottle_1", "a")], brief="The two parts are in each other's nests. Swap them.")


def shift(r, robot, n=4):
    """New here, not in the game: n parts at once, some stacked, oily or sitting in another part's tray, often with a person around."""
    P, O, goal = {}, {}, []; kinds = ["gear", "bottle", "box", "shaft", "cover", "gear", "bottle", "box"] + (["plate", "tile"] if robot == "multi_arm" else [])
    ids = []
    for i in range(n):
        x = 0.2 * (i % 4); y = 0.5 if i < 4 else 0.28
        P[f"shelf_{i+1}"] = spot(fix(-0.8 + x, 2), y, f"shelf {i+1}"); P[f"tray_{i+1}"] = spot(fix(0.2 + x, 2), y, f"tray {i+1}", "tray")
    for i, y in enumerate((0.62, 0.8)): P[f"spare_{i+1}"] = spot(0, y, f"spare table {i+1}")
    trays = r.shuffle([f"tray_{i+1}" for i in range(n)])
    for i in range(n):
        k = kinds.pop(int(r() * len(kinds))); j = f"{k}_{i+1}"; on = f"shelf_{i+1}"; u = r()
        if i and u < 0.25 and not (k in ("plate", "tile") and O[ids[-1]]["on"] in O) and not any(O[q]["on"] == ids[-1] for q in ids): on = ids[-1]                         # stacked on the part before it
        elif i and u < 0.45 and not any(o["on"] == trays[i - 1] for o in O.values()): on = trays[i - 1]         # in the way
        greasy = k in ("gear", "shaft", "plate") and r() < 0.4
        O[j] = part(r, k, on, oily=greasy); ids.append(j); goal.append(at(j, trays[i], **({"clean": True} if greasy else {})))
    return dict(places=P, objects=O, goal=goal, base=dict(x=0, y=0), brief="Bring every part to its tray.", **({"person": visits(r)} if r() < 0.6 else {}))


TEMPLATES = dict(kitting=(kitting, ["gripper_arm", "multi_arm", "mobile_arm"]), oily=(oily, ["gripper_arm", "suction_arm", "multi_arm"]), buried=(buried, ["gripper_arm", "multi_arm"]),
                 gearbox=(gearbox, ["multi_arm"]), shared=(shared, ["gripper_arm", "suction_arm", "multi_arm"]), swap=(swap, ["gripper_arm", "multi_arm", "mobile_arm"]), shift=(shift, ["gripper_arm", "multi_arm"]))


def build(template, seed, robot=None, **kw):
    f, robots = TEMPLATES[template]; h = 7
    for c in template: h = h * 31 + ord(c)
    r = Rng(seed * 7919 + h); robot = robot or r.pick(robots); assert robot in robots, f"{template} does not support {robot}"
    return dict(id=f"{template}-{robot}-{seed}", template=template, seed=seed, robot=robot) | f(r, robot, **kw)


class Unsolvable(Exception): pass


def solve(scn, state=None, fair=False):
    """Reference plan from any state; a proof that the task can be done.
    Normally it sees the hidden properties and knows when people come. With fair=True it uses only what a player can know:
    it inspects each part before touching it and moves only inside the window that wait_clear promised."""
    robot = ROBOTS[scn["robot"]]; plan = []; box = [copy.deepcopy(state) if state else init_state(scn)]; safe = [-1.0]
    def push(**act):
        if fair and act["type"] == "pick" and act["object"] not in box[0]["known"]: push(type="inspect", object=act["object"])
        if fair and scn.get("person"):
            if box[0]["t"] + duration(box[0], act) > safe[0]:
                plan.append(dict(type="wait_clear")); box[0] = run(scn, plan[-1:], box[0])["state"]; safe[0] = box[0]["t"] + CLEAR_WINDOW
        for _ in range(2):
            r = run(scn, [act], box[0]); f = r["failure"]
            if not f: plan.append(act); box[0] = r["state"]; return
            if f["code"] != "PERSON_IN_CELL": raise Unsolvable(f"{scn['id']}: {act} gave {f['code']}")
            plan.append(dict(type="wait_clear")); box[0] = run(scn, plan[-1:], box[0])["state"]
        raise Unsolvable(f"{scn['id']}: no gap for {act}")
    def reach(p):
        st = box[0]
        if dist(st["base"], p) <= robot["reach"]: return
        d = sorted((k for k, q in st["docks"].items() if dist(q, p) <= robot["reach"]), key=lambda k: dist(st["docks"][k], st["base"]))
        if not d: raise Unsolvable("unreachable")
        push(type="drive_to", target=d[0])
    def grasp(i, precise):
        o = box[0]["objects"][i]; fits = lambda a: (o["depth"] if a == "side" else o["width"]) <= robot["maxWidth"]
        tool = "gripper" if "gripper" in robot["tools"] and (fits("top") or fits("side")) else "suction"; cap = min(robot["maxForce"], o["crush"] * 0.8)
        speed = next((s for s in (["slow"] if precise else ["fast", "normal", "slow"]) if needed_force(o, tool, ACCEL[s]) * 1.35 <= cap), None)
        return tool, cap, speed, "top" if fits("top") else "side"
    def put(target, speed, insert):
        reach(box[0]["places"][target])
        if insert: push(type="insert", target=target, speed=speed, align="vision" if box[0]["places"][target]["clearance"] >= 1 else "touch")
        else: push(type="place", target=target, speed=speed)
    def park(avoid=None):
        st = box[0]; goals = {g["place"] for g in scn["goal"]}
        p = next((k for k, q in st["places"].items() if k != avoid and k not in goals and q["kind"] == "table" and not occupants(st, k) and dist(st["base"], q) <= robot["reach"]), None)
        if not p: raise Unsolvable("nowhere to put things")
        return p
    def move(i, target, insert=False, clean=False):
        while t := on_top_of(box[0], i): move(t, park())
        if q := occupants(box[0], target): move_away(q[0], target)
        reach(object_pos(box[0], i)); g = grasp(i, insert)
        if box[0]["objects"][i]["oily"] and (clean or g[0] == "suction" or not g[2]): push(type="wipe", object=i); g = grasp(i, insert)
        if box[0]["tool"] != g[0]: push(type="change_tool", tool=g[0])
        if not g[2]: raise Unsolvable(f"no safe grip for {i}")
        push(type="pick", object=i, force=math.floor(min(g[1], math.ceil(needed_force(box[0]["objects"][i], g[0], ACCEL[g[2]]) * 1.35))), approach=g[3]); put(target, g[2], insert)
    def move_away(i, avoid): move(i, park(avoid))
    if box[0]["held"]:   # started with something in the hand
        st = box[0]; i = st["held"]["id"]; o = st["objects"][i]
        speed = next((s for s in ("fast", "normal", "slow") if st["held"]["force"] >= needed_force(o, st["tool"], ACCEL[s])), None)
        if not speed: raise Unsolvable("grip in hand too weak to move")
        put(park(), speed, False)
    for g in scn["goal"]:
        st = box[0]
        if goal_item_met(st, g): continue
        if g["type"] == "fastened":
            if st["tool"] != "driver": push(type="change_tool", tool="driver")
            push(type="fasten", target=g["place"])
        elif st["objects"][g["object"]]["on"] == g["place"]: push(type="wipe", object=g["object"])
        else: move(g["object"], g["place"], st["places"][g["place"]]["kind"] == "fixture", g.get("clean", False))
    if not goal_met(box[0], scn["goal"]): raise Unsolvable("reference plan misses the goal")
    return plan


def _faults(p, i, scn, r):
    """Ways the previous operator went wrong at step i."""
    a = p[i]; t = a["type"]; out = {}
    if t == "pick":
        o = scn["objects"][a["object"]]
        out["weak_grip"] = [{**a, "force": max(3, int(needed_force(o, "gripper") * 0.6))}]
        out["marginal_grip"] = [{**a, "force": math.ceil(needed_force(o, "gripper", 0.2))}]
        out["wrong_side"] = [{**a, "approach": "side" if a["approach"] == "top" else "top"}]
    if t in ("place", "insert") and a["speed"] != "fast": out["rush"] = [{**a, "speed": "fast"}]
    if t == "insert" and a["align"] == "touch": out["trust_camera"] = [{**a, "align": "vision"}]
    if t in ("wipe", "wait_clear", "change_tool", "drive_to", "fasten"): out["skip"] = []
    if t == "place": out["wrong_target"] = [{**a, "target": r.pick([k for k, q in scn["places"].items() if q["kind"] != "fixture" and k != a["target"]])}]
    return out


def handover(scn, seed):
    """Break the reference plan and stop where it stopped. Returns dict(plan, failure, state, ...) of a mess that can still be repaired, or None."""
    r = Rng(seed * 6151 + 3); good = solve(scn); by = {}
    for i in range(len(good)):
        for name, new in _faults(good, i, scn, r).items(): by.setdefault(name, []).append((i, new))
    for name in r.shuffle(sorted(by)):
        for i, new in r.shuffle(by[name]):
            plan = good[:i] + new + good[i + 1:]; res = run(scn, plan); st = res["state"]
            if any(o.get("broken") for o in st["objects"].values()): continue
            if not res["failure"] and goal_met(st, scn["goal"]): continue
            try: solve(scn, st)
            except Unsolvable: continue
            f = res["failure"] or dict(step=len(plan), code="GOAL_NOT_MET", symptom="The robot finished every step, but the job is not done.")
            return dict(plan=plan[: f["step"] + 1], failure=f, state=st, fault=name)
    return None


def specs(templates, first_seed, mess, parts, deadline=0):
    """Endless, repeatable stream of job descriptions, cycling over the kinds."""
    for i in itertools.count():
        t = templates[i % len(templates)]; k = i // len(templates); robots = TEMPLATES[t][1]
        yield dict(template=t, seed=first_seed + k, robot=robots[k % len(robots)], mess=int((k + 1) * mess) > int(k * mess), **({"n": parts} if t == "shift" else {}), **({"deadline": deadline} if deadline else {}))
