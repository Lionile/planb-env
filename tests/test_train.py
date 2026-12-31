import json, sys, unittest
from itertools import islice
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "train"))
from trl_env import PlanBEnv, solved
from planb.taskset import specs
from planb.worlds import TEMPLATES, solve


class Trl(unittest.TestCase):
    def test_solver_scores_one_and_idle_scores_zero(self):
        for sp in islice(specs(list(TEMPLATES), 0, 0.5, 6, 1.1), 42):
            a, b = PlanBEnv(), PlanBEnv(); text = a.reset(spec=json.dumps(sp)); b.reset(spec=json.dumps(sp)); self.assertIn("THE CELL NOW", text)
            self.assertIn("Invalid steps", a.run_steps([{"type": "fly"}])); a.run_steps(solve(a.scn, a.ses["st"], fair=True)); self.assertEqual(solved([a, b]), [1.0, 0.0])
if __name__ == "__main__": unittest.main()
