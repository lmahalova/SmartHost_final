import { useState } from "react";

const SHOWN = 6;

/** "Why this price?": the plain-language summary, then the model's factor contributions as readable rows. */
export default function FactorList({ result, formatPrice }) {
  const [all, setAll] = useState(false);
  const base = result.factors.find((f) => f.feature === "modelBase");
  const rows = result.factors
    .filter((f) => f.feature !== "modelBase" && Math.abs(f.impact) >= 0.5)
    .sort((a, b) => Math.abs(b.impact) - Math.abs(a.impact));
  const visible = all ? rows : rows.slice(0, SHOWN);
  const max = Math.max(...rows.map((f) => Math.abs(f.impact)), 1);

  return (
    <section className="section" aria-labelledby="why-title">
      <h3 id="why-title">Why this price?</h3>
      <p className="summary">{result.summary}</p>
      {result.summarySource === "ai" && (
        <p className="muted small">Written by Gemini from the model's numbers. The price itself comes from the model.</p>
      )}
      {base && <p className="muted small">Starting point for any listing: {formatPrice(base.impact)}. Each detail moves it:</p>}
      <ul className="factors">
        {visible.map((f) => (
          <li key={f.feature}>
            <span>{f.label}</span>
            <span className="f-bar" aria-hidden>
              <span className={f.impact >= 0 ? "pos" : "neg"} style={{ width: `${(Math.abs(f.impact) / max) * 100}%` }} />
            </span>
            <span className={"f-val " + (f.impact >= 0 ? "pos" : "neg")}>
              {f.impact >= 0 ? "+" : "−"}{formatPrice(Math.abs(f.impact))}
            </span>
          </li>
        ))}
      </ul>
      {rows.length > SHOWN && (
        <button type="button" className="btn ghost small show-more" aria-expanded={all} onClick={() => setAll((a) => !a)}>
          {all ? "Show fewer" : `Show all ${rows.length} factors`}
        </button>
      )}
    </section>
  );
}
