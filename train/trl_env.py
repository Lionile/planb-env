"""PlanB for Hugging Face TRL (`GRPOTrainer(environment_factory=PlanBEnv, reward_funcs=solved)`), for training on a single GPU.
The dataset needs a `prompt` column (one user message with the text "Read the job.") and a `spec` column with JSON from planb.taskset.specs.
NOT YET RUN WITH TRL: tests/test_train.py checks only this class. Check the names against the TRL version you install."""
import json
from planb.cell import Step, judge, prompt, run_steps, start


class PlanBEnv:
    def __init__(self): self.scn = self.ses = None

    def reset(self, **row) -> str:
        spec = row["spec"]; self.scn, self.ses = start(json.loads(spec) if isinstance(spec, str) else spec)
        return prompt(self.scn, self.ses)

    def run_steps(self, steps: list[dict]) -> str:
        """Carry out a list of steps in order. Stops at the first step that fails.

        Args:
            steps: The steps. Each has a "type" and the arguments of that type, for example {"type": "pick", "object": "gear_1", "force": 20, "approach": "top"}.

        Returns:
            What happened, and the cell as it is now.
        """
        try: acts = [Step(**s) for s in steps]
        except Exception as e: return f"Invalid steps: {str(e)[:300]}"
        self.ses, text = run_steps(self.scn, self.ses, acts); return text


def solved(environments, **_) -> list[float]:
    return [float(judge(e.scn, e.ses)["solved"]) for e in environments]
