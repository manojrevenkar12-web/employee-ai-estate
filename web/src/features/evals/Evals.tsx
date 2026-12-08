import type { Summary } from "../../data/types";
import { LANG, pct } from "../../ui/format";

const RUNS: [string, string][] = [
  ["small", "Small model (shipped)"],
  ["small_next", "Cheaper upgrade"],
  ["large", "Large model (second read)"],
];

export function Evals({ evals }: { evals: Summary["evals"] }) {
  const langs = Object.keys(evals.runs.small.by_language);
  const gate = evals.gates.small_to_small_next;
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Category read right</th>
              {langs.map((l) => (
                <th scope="col" key={l}>
                  {LANG[l] ?? l}
                </th>
              ))}
              <th scope="col">$ per 1,000</th>
            </tr>
          </thead>
          <tbody>
            {RUNS.map(([k, l]) => (
              <tr key={k}>
                <th scope="row">{l}</th>
                {langs.map((x) => {
                  const bad = k === "small_next" && gate.languages[x]?.regressed;
                  return (
                    <td key={x} className={`num${bad ? " bad" : ""}`}>
                      {pct(evals.runs[k].by_language[x], 1)}
                    </td>
                  );
                })}
                <td className="num">${evals.runs[k].usd_per_1000.toFixed(3)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="small">
        The upgrade is <span className={gate.pass ? "ok" : "no"}>{gate.pass ? "shipped" : "blocked"}</span>
        {gate.regressed.length > 0 && <> because {gate.regressed.map((r) => LANG[r.split(":")[1]] ?? r.split(":")[1]).join(", ")} got worse</>}.
      </p>
    </>
  );
}
