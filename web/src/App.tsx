import type { Example, Summary } from "./data/types";
import { useJson } from "./data/useJson";
import { Claims } from "./features/claims/Claims";
import { Designs } from "./features/designs/Designs";
import { Evals } from "./features/evals/Evals";
import "./features/features.css";
import { TicketPath } from "./features/path/TicketPath";
import { Seats } from "./features/seats/Seats";
import { one, pct, usd } from "./ui/format";

const HINT = "Run `uv run eae dev`, then `uv run eae readme`.";

export default function App() {
  const { state, reload } = useJson<Summary>("data/summary.json", HINT);
  const ex = useJson<Example[]>("data/examples.json", HINT);
  if (state.status === "loading")
    return (
      <main className="page" role="status" aria-label="Loading results">
        <div className="skeleton" style={{ height: 140, width: "70%", marginBottom: 32 }} />
        <div className="skeleton" style={{ height: 320 }} />
      </main>
    );
  if (state.status === "error")
    return (
      <main className="page state" role="alert">
        <h2>The results did not load</h2>
        <p>{state.message}</p>
        <button className="retry" onClick={reload}>
          Try again
        </button>
      </main>
    );
  const r = state.data;
  const s = r.summary;
  const p = s.desk.platform;
  return (
    <main className="page">
      <header className="hero">
        <p className="where">
          Employee AI estate · {s.tickets.toLocaleString("en-GB")} tickets from {s.employees.toLocaleString("en-GB")} simulated employees ·{" "}
          {r.split === "heldout" ? "held-out" : "dev"} companies, seeds {r.seeds.join(", ")}
        </p>
        <h1>
          {one(p.wrong_actions_per_1000)} wrong actions per 1,000 tickets. <span className="was">By hand, {one(s.desk.service_desk.wrong_actions_per_1000)}.</span>
        </h1>
        <div className="facts">
          <div className="fact">
            <b className="num">{pct(p.resolved_no_person)}</b>
            <span>of tickets resolved with no person involved</span>
          </div>
          <div className="fact">
            <b className="num">{usd(s.licence_saved_usd_month)}</b>
            <span>a month of AI licences saved ({pct(s.licence_saved_share)}), without taking seats people need</span>
          </div>
          <div className="fact">
            <b className="num">
              {s.agents.platform.risky_reached_company} of {s.agents.platform.risky}
            </b>
            <span>risky employee-built agents reached the whole company</span>
          </div>
        </div>
      </header>

      <section className="section" aria-labelledby="path">
        <h2 id="path">A ticket's path</h2>
        <p>The model reads the ticket. Every action then goes through the gateway as the agent's own identity, and the gateway checks it against the company's facts.</p>
        {ex.state.status === "ready" ? (
          <TicketPath examples={ex.state.data} />
        ) : ex.state.status === "error" ? (
          <p role="note" className="muted">
            Example tickets are not available: {ex.state.message}
          </p>
        ) : (
          <div className="skeleton" style={{ height: 360 }} />
        )}
      </section>

      <section className="section" aria-labelledby="designs">
        <h2 id="designs">Four service desks on the same tickets</h2>
        <Designs desk={s.desk} />
      </section>

      <section className="section" aria-labelledby="seats">
        <h2 id="seats">Licences and employee-built agents</h2>
        <Seats seats={s.seats} agents={s.agents} />
      </section>

      <section className="section" aria-labelledby="evals">
        <h2 id="evals">Would the triage model upgrade ship?</h2>
        <Evals evals={r.evals} />
      </section>

      <section className="section" aria-labelledby="claims">
        <h2 id="claims">Claims written before the held-out run</h2>
        <Claims claims={r.claims} />
      </section>
    </main>
  );
}
