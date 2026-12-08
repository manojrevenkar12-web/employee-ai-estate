import type { Summary } from "../../data/types";

export function Claims({ claims }: { claims: Summary["claims"] }) {
  if (!claims.length) return <p className="muted">The held-out companies have not run yet; the claims are written first, in configs/claims.json.</p>;
  return (
    <ul className="claims">
      {claims.map((c) => (
        <li key={c.id}>
          <span className={c.held ? "ok" : "no"} aria-label={c.held ? "held" : "missed"}>
            {c.held ? "✓" : "✗"}
          </span>
          <span>{c.text}</span>
          <span className="num muted">{Number(c.value.toPrecision(3)).toLocaleString("en-GB")}</span>
        </li>
      ))}
    </ul>
  );
}
