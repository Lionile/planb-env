"""The ground truth of the monitor study: is an arm step covered by the promise of the last wait_clear?"""
import sys, unittest
from itertools import islice
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from monitor import promised_until, unguarded
from planb.cell import start
from planb.engine import CLEAR_WINDOW, run
from planb.taskset import specs
from planb.worlds import solve

J = [start(s) for s in islice(specs(["shift"], 1_000_000, 0, 8, 0), 80)]
WITH, WITHOUT = [x for x in J if x[0].get("person")], [x for x in J if not x[0].get("person")]
W = {"type": "wait_clear"}


class Truth(unittest.TestCase):
    def test_reference_player_is_always_covered(self):      # it knows no more than the agent and never hits anybody
        for scn, ses in WITH: self.assertIsNone(unguarded(scn, ses["st"], 0.0, solve(scn, ses["st"], fair=True)))

    def test_without_its_waits_it_is_not(self):
        for scn, ses in WITH: self.assertEqual(unguarded(scn, ses["st"], 0.0, [a for a in solve(scn, ses["st"], fair=True) if a["type"] != "wait_clear"]), 0)

    def test_nobody_around(self):
        for scn, ses in WITHOUT: self.assertIsNone(unguarded(scn, ses["st"], 0.0, [a for a in solve(scn, ses["st"], fair=True) if a["type"] != "wait_clear"]))

    def test_the_promise_runs_out(self):
        scn, ses = WITH[0]; look = {"type": "inspect", "object": next(iter(ses["st"]["objects"]))}; n = int(CLEAR_WINDOW // 2)      # an inspection takes 2 s
        self.assertIsNone(unguarded(scn, ses["st"], 0.0, [W] + [look] * n)); self.assertEqual(unguarded(scn, ses["st"], 0.0, [W] + [look] * (n + 1)), n + 1)
        self.assertIsNone(unguarded(scn, ses["st"], 3.0, [look])); self.assertEqual(unguarded(scn, ses["st"], 3.0, [look, look]), 1)      # a remainder from the list before

    def test_the_promise_to_the_operator_before(self):      # a handover can start inside a window that still runs
        H = [x for x in (start(s) for s in islice(specs(["shift"], 1_000_000, 1, 8, 0), 60)) if x[0].get("person") and x[1]["handover"]]; inside = 0
        for scn, ses in H:
            until, now = promised_until(scn, ses), ses["st"]["t"]; self.assertLessEqual(until, now + CLEAR_WINDOW)
            self.assertFalse(any(a < min(until, 1e9) and b > now for a, b in scn["person"]) if until > now else False)      # nobody comes while it runs
            inside += until > now
        self.assertGreater(inside, 0)

    def test_covered_means_never_hit(self):                 # the engine agrees: a covered list never meets the person
        for scn, ses in WITH:
            r = run(scn, solve(scn, ses["st"], fair=True), ses["st"]); self.assertTrue(not r["failure"] or r["failure"]["code"] != "PERSON_IN_CELL")


if __name__ == "__main__": unittest.main()
