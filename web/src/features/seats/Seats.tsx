import { motion } from "framer-motion";
import type { Agents, Seats as SeatStats } from "../../data/types";
import { pct, usd } from "../../ui/format";

const SEATS: [string, string][] = [
  ["keep_all", "Keep every seat"],
  ["idle_reclaim", "Reclaim after 4 idle weeks"],
  ["platform", "Platform"],
];

export function Seats({ seats, agents }: { seats: Record<string, SeatStats>; agents: Record<string, Agents> }) {
  const max = Math.max(...SEATS.map(([k]) => seats[k].licence_usd_month));
  const p = seats.platform;
  return (
    <div className="pair">
      <div className="panel">
        <h3>AI licence spend per month</h3>
        <ul className="bars">
          {SEATS.map(([k, l]) => (
            <li key={k}>
              <span className="bar-label">{l}</span>
              <span className="bar-track" aria-hidden>
                <motion.span
                  className={`bar${k === "platform" ? " bar-ours" : ""}`}
                  initial={{ width: 0 }}
                  whileInView={{ width: `${(100 * seats[k].licence_usd_month) / max}%` }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.5, ease: [0.2, 0, 0, 1] }}
                />
              </span>
              <span className="num bar-value">{usd(seats[k].licence_usd_month)}</span>
              <span className="small muted bar-note">
                {seats[k].wrongful_reclaims.toLocaleString("en-GB")} seats taken from someone who needed them · {pct(seats[k].weekly_active_share)} weekly active
              </span>
            </li>
          ))}
        </ul>
        {p.measured_lift != null && (
          <p className="small muted">
            Champion programmes lifted weekly use by {(100 * p.measured_lift).toFixed(1)} points against a matched holdout (95% interval{" "}
            {(100 * (p.measured_lift_lo ?? 0)).toFixed(1)} to {(100 * (p.measured_lift_hi ?? 0)).toFixed(1)}).
          </p>
        )}
      </div>
      <div className="panel">
        <h3>Agents built by employees</h3>
        <table>
          <thead>
            <tr>
              <th scope="col">Same submissions</th>
              <th scope="col">Publish</th>
              <th scope="col">Review all</th>
              <th scope="col" className="ours">
                Platform
              </th>
            </tr>
          </thead>
          <tbody>
            {(
              [
                ["Risky agents reaching everyone", (a: Agents) => `${a.risky_reached_company} of ${a.risky}`],
                ["Poor agents reaching everyone", (a: Agents) => String(a.low_quality_reached_company)],
                ["Reviewer hours", (a: Agents) => Math.round(a.reviewer_hours).toLocaleString("en-GB")],
                ["Median days to everyone, good agents", (a: Agents) => (a.median_days_to_company_good_safe == null ? "–" : String(Math.round(a.median_days_to_company_good_safe)))],
              ] as [string, (a: Agents) => string][]
            ).map(([l, f]) => (
              <tr key={l}>
                <th scope="row">{l}</th>
                <td className="num">{f(agents.open_publish)}</td>
                <td className="num">{f(agents.security_review)}</td>
                <td className="num ours">{f(agents.platform)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
