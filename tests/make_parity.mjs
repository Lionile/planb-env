// Writes tests/parity.jsonl from the original JavaScript engine.  node tests/make_parity.mjs PATH_TO_robot-planb > tests/parity.jsonl
import { resolve } from "node:path"; import { pathToFileURL } from "node:url";
const at = (f) => import(pathToFileURL(resolve(process.argv[2], "engine", f)));
const { TEMPLATES, buildScenario } = await at("scenarios.js"), { simulate } = await at("sim.js"), { solve } = await at("solver.js"), { breakPlan } = await at("faults.js");
for (const [t, T] of Object.entries(TEMPLATES)) for (const robot of T.robots) for (let seed = 0; seed < 12; seed++) {
  const s = buildScenario(t, seed, robot), good = solve(s), b = breakPlan(s, good, seed), out = [];
  for (const plan of [good, b?.plan].filter(Boolean)) { const r = simulate(s, plan); out.push({ plan, t: r.state.t, code: r.failure?.code ?? null, step: r.failure?.step ?? null, on: Object.fromEntries(Object.entries(r.state.objects).map(([k, o]) => [k, o.on])) }); }
  console.log(JSON.stringify({ t, robot, seed, objects: s.objects, places: s.places, person: s.person ?? [], goal: s.goal, out }));
}
