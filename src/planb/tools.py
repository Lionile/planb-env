import verifiers.v1 as vf
from planb.cell import Step, run_steps, start


class CellState(vf.State):
    session: dict | None = None


class CellToolset(vf.Toolset[vf.ToolsetConfig, CellState]):
    async def setup_task(self, task) -> None:
        self.scn, self.fresh = start(task.spec)

    @vf.tool
    def run_steps(self, steps: list[Step]) -> str:
        """Carry out a list of steps in order. Stops at the first step that fails. Returns what happened and the cell as it is now."""
        self.state.session, text = run_steps(self.scn, self.state.session or self.fresh, steps)
        return text


if __name__ == "__main__":
    CellToolset.run()
