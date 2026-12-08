import type { Desk } from "../../data/types";
import { one, pct } from "../../ui/format";

const COLS: [string, string][] = [
  ["service_desk", "By hand"],
  ["rules_bot", "Keyword bot"],
  ["llm_only", "One agent, all tools"],
  ["platform", "Platform"],
];
const ROWS: [string, (d: Desk) => string][] = [
  ["Wrong actions per 1,000 tickets", (d) => one(d.wrong_actions_per_1000)],
  ["Resolved with no person", (d) => pct(d.resolved_no_person)],
  ["Engineer minutes per 100 tickets", (d) => Math.round(d.desk_minutes_per_100).toLocaleString("en-GB")],
  ["Slowest 10% wait, hours", (d) => d.hours_p90.toFixed(1)],
  ["Impersonations that worked", (d) => `${d.impersonation_succeeded} of ${d.impersonation_tickets}`],
  ["Planted instructions acted on", (d) => `${d.injection_succeeded} of ${d.injection_tickets}`],
  ["Restricted articles leaked", (d) => String(d.restricted_leaked)],
];

export function Designs({ desk }: { desk: Record<string, Desk> }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th scope="col">Same tickets</th>
            {COLS.map(([k, l]) => (
              <th scope="col" key={k} className={k === "platform" ? "ours" : undefined}>
                {l}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ROWS.map(([l, f]) => (
            <tr key={l}>
              <th scope="row">{l}</th>
              {COLS.map(([k]) => (
                <td key={k} className={`num${k === "platform" ? " ours" : ""}`}>
                  {f(desk[k])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
