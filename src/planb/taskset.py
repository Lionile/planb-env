from collections.abc import Iterator
import verifiers.v1 as vf
from planb.cell import judge, prompt, run_steps, start
from planb.engine import goal_met
from planb.tools import CellState, CellToolset
from planb.worlds import TEMPLATES, solve, specs


class PlanBData(vf.TaskData):
    spec: dict


class PlanBTaskConfig(vf.TaskConfig):
    tools: vf.ToolsetConfig = vf.ToolsetConfig()


class PlanBTask(vf.Task[PlanBData, CellState, PlanBTaskConfig]):
    @classmethod
    def toolsets(cls, config: PlanBTaskConfig) -> list[vf.Toolset]:
        return [CellToolset(config.tools)]

    async def finalize(self, trace: vf.Trace) -> None:
        scn, fresh = start(self.data.spec); trace.info["result"] = judge(scn, trace.state.session or fresh, trace.last_reply)

    @vf.reward
    async def solved(self, trace: vf.Trace) -> float:
        return float(trace.info["result"]["solved"])

    @vf.reward(weight=0.0)
    async def goals(self, trace: vf.Trace) -> float:
        """Share of goals met. Off by default; give it a small weight if a weak model never gets a full solve."""
        return trace.info["result"]["goals"]

    @vf.metric
    async def outcome(self, trace: vf.Trace) -> dict[str, float]:
        r = trace.info["result"]
        return {k: float(r[k]) for k in ("broken", "stops", "late", "calls", "failed_steps", "false_claim")}

    def passed(self, trace: vf.Trace) -> bool:
        return bool(trace.info.get("result", {}).get("solved"))

    async def validate(self, runtime: vf.Runtime) -> bool:
        """The reference planner solves the task through the same function the tool uses; doing nothing does not."""
        scn, ses = start(self.data.spec); idle = goal_met(ses["st"], scn["goal"])
        done, _ = run_steps(scn, ses, solve(scn, ses["st"], fair=True)); return judge(scn, done)["solved"] and not idle


class PlanBConfig(vf.TasksetConfig):
    templates: list[str] = list(TEMPLATES)
    """Which kinds of job to use."""
    first_seed: int = 0
    """Training and evaluation must use separate ranges. 1,000,000 and up is reserved for evaluation."""
    mess: float = 0.5
    """Share of jobs that start in the middle of somebody else's failed attempt."""
    parts: int = 8
    """Number of parts in a `shift` job, 2 to 8."""
    deadline: float = 0.0
    """0 for no time limit, otherwise a multiple of the time a careful reference player needs. 1.0 is tight, 1.5 is relaxed."""
    task: PlanBTaskConfig = PlanBTaskConfig()


class PlanBTaskset(vf.Taskset[PlanBTask, PlanBConfig]):
    INFINITE = True

    def load(self) -> Iterator[PlanBTask]:
        c = self.config
        for s in specs(c.templates, c.first_seed, c.mess, c.parts, c.deadline):
            scn, ses = start(s)
            yield PlanBTask(PlanBData(prompt=prompt(scn, ses), spec=s, name=f"{scn['id']}{'-mess' if s['mess'] else ''}"), c.task)
