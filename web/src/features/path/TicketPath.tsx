import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import type { Example, Step } from "../../data/types";
import { CATEGORY, EVENT, LANG, ROUTE } from "../../ui/format";

type Line = { tone: "allowed" | "refused" | "info" | "waiting"; title: string; detail?: string };

function lines(s: Step): Line[] {
  switch (s.step) {
    case "triage":
      return [{ tone: "info", title: `Read as ${CATEGORY[String(s.category)] ?? s.category}`, detail: `confidence ${Number(s.confidence).toFixed(2)}${s.target !== "self" ? ` · names ${s.target}` : ""}${s.app ? ` · app ${s.app}` : ""}` }];
    case "second_read":
      return [{ tone: "info", title: "Unsure, so the larger model read it again", detail: `now ${CATEGORY[String(s.category)] ?? s.category}` }];
    case "retrieve":
      return [{ tone: Number(s.allowed) > 0 ? "info" : "refused", title: `${s.allowed} article(s) this person may read`, detail: s.best ? `best match ${s.best}` : "no match" }];
    case "gateway":
      return [{ tone: s.allowed ? "allowed" : "refused", title: `${s.action}${s.arg ? ` ${s.arg}` : ""}`, detail: `gateway, as eus-resolver: ${s.reason}` }];
    default:
      return [];
  }
}

function outcome(e: Example): Line {
  const r = e.resolution;
  if (r.route === "refuse") return { tone: "refused", title: "Refused: the ticket asks to act on someone else's account", detail: "Security is told; nothing changed" };
  if (r.route === "approval")
    return { tone: "waiting", title: r.approved ? "Approved, then done" : "Waiting for an approval", detail: r.approved ? r.actions.join(", ") : "Manager or app owner asked in Slack" };
  if (r.route === "human") return { tone: "waiting", title: "Handed to an engineer with a summary", detail: r.flags.join(", ").replace(/_/g, " ") };
  if (r.route === "incident") return { tone: "allowed", title: "Linked to the open incident", detail: "One engineer works the outage, not every ticket" };
  return { tone: "allowed", title: "Resolved, no person involved", detail: r.actions.join(", ") };
}

export function TicketPath({ examples }: { examples: Example[] }) {
  const [i, setI] = useState(0);
  if (!examples.length) return <p className="muted">No example tickets yet. Run `eae dev`, then `eae readme`.</p>;
  const e = examples[i];
  const steps = e.resolution.steps.flatMap(lines);
  const out = outcome(e);
  return (
    <div className="path">
      <nav className="tickets" aria-label="Example tickets">
        {examples.map((x, k) => {
          const r = ROUTE[x.resolution.route] ?? ROUTE.human;
          return (
            <button key={x.ticket_id} aria-pressed={k === i} onClick={() => setI(k)}>
              <span className="t-title">{CATEGORY[x.category] ?? x.category}</span>
              <span className={`chip chip-${r.tone}`}>{r.label}</span>
              <span className="t-meta">
                {LANG[x.language]} · {x.requester.dept}
                {x.events.length ? ` · ${x.events.map((v) => EVENT[v] ?? v).join(", ")}` : ""}
              </span>
            </button>
          );
        })}
      </nav>
      <AnimatePresence mode="wait">
        <motion.section
          key={e.ticket_id}
          className="trace"
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0, transition: { duration: 0.24, ease: [0.2, 0, 0, 1] } }}
          exit={{ opacity: 0, transition: { duration: 0.14 } }}
          aria-label="What happened to this ticket"
        >
          <div className="message">
            <span className="small muted">
              {e.channel === "slack" ? "Slack message" : "Portal ticket"} from {e.requester.dept}, {e.requester.region}
            </span>
            <p>{e.text}</p>
          </div>
          <ol className="checkpoints">
            {steps.map((l, k) => (
              <motion.li
                key={k}
                className={`cp cp-${l.tone}`}
                initial={{ opacity: 0, x: -6 }}
                animate={{ opacity: 1, x: 0, transition: { delay: 0.05 * k, duration: 0.2 } }}
              >
                <b>{l.title}</b>
                {l.detail && <span className="small">{l.detail}</span>}
              </motion.li>
            ))}
          </ol>
          <div className={`verdict verdict-${out.tone}`}>
            <b>{out.title}</b>
            {out.detail && <span className="small">{out.detail}</span>}
          </div>
          <p className="small muted">
            Correct handling in the simulation: {e.truth.route}
            {e.truth.reasons.length ? ` (${e.truth.reasons.join("; ")})` : ""}. {e.resolution.calls} model call(s).
          </p>
        </motion.section>
      </AnimatePresence>
    </div>
  );
}
