import json, unittest
from collections import Counter
from pathlib import Path
from planb.engine import goal_met, run
from planb.worlds import TEMPLATES, build, handover, solve


class Parity(unittest.TestCase):
    def test_same_worlds_and_outcomes_as_the_original(self):
        n = 0
        for c in map(json.loads, (Path(__file__).parent / "parity.jsonl").read_text().splitlines()):
            s = build(c["t"], c["seed"], c["robot"])
            for k, o in c["objects"].items(): self.assertEqual({q: v for q, v in o.items() if q not in ("height", "hue")}, s["objects"][k], s["id"])
            self.assertEqual({k: (p["x"], p["y"], p.get("clearance")) for k, p in c["places"].items()}, {k: (p["x"], p["y"], p.get("clearance")) for k, p in s["places"].items()})
            self.assertEqual(c["person"], s.get("person") or []); self.assertEqual(c["goal"], s["goal"])
            for o in c["out"]:
                r = run(s, o["plan"]); f = r["failure"]; met = goal_met(r["state"], s["goal"]); n += 1
                self.assertEqual(o["code"], f["code"] if f else None if met else "GOAL_NOT_MET", (s["id"], o["plan"], f))
                self.assertAlmostEqual(o["t"], r["state"]["t"], 6); self.assertEqual(o["on"], {k: v["on"] for k, v in r["state"]["objects"].items()})
        self.assertGreater(n, 300)


class Worlds(unittest.TestCase):
    def test_every_world_and_handover_can_be_solved(self):
        faults, none = Counter(), 0
        for t, (_, robots) in TEMPLATES.items():
            for robot in robots:
                for seed in range(100, 130):
                    s = build(t, seed, robot); self.assertTrue(goal_met(run(s, solve(s))["state"], s["goal"]))
                    h = handover(s, seed)
                    if not h: none += 1; continue
                    faults[h["failure"]["code"]] += 1; r = run(s, solve(s, h["state"]), h["state"])
                    self.assertIsNone(r["failure"]); self.assertTrue(goal_met(r["state"], s["goal"]))
        print("\nhandover symptoms", dict(faults), "none possible", none)
    def test_a_careful_player_without_hidden_knowledge_can_win(self):
        from planb.cell import judge, run_steps, start
        from planb.taskset import specs
        from itertools import islice
        for parts in (2, 5, 8):
            for sp in islice(specs(list(TEMPLATES), 500, 0.5, parts, 1.0), 210):
                scn, ses = start(sp); plan = solve(scn, ses["st"], fair=True); seen = set(ses["st"]["known"])
                for a in plan:
                    if a["type"] == "inspect": seen.add(a["object"])
                    if a["type"] == "pick": self.assertIn(a["object"], seen)
                done, _ = run_steps(scn, ses, plan[:60]); self.assertTrue(judge(scn, done)["solved"], (sp, len(plan), judge(scn, done)))
    def test_same_seed_same_world(self):
        self.assertEqual(build("shift", 5), build("shift", 5)); self.assertNotEqual(build("shift", 5), build("shift", 6))


if __name__ == "__main__": unittest.main()
