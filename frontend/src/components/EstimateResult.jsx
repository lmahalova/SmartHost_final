import { formatEstimatedPrice } from "../estimateCurrency.js";
import { capitalize } from "./fields.jsx";

const STATUS_TEXT = {
  underpriced: { label: "Underpriced", text: "Your current price is below the fair range — you may be losing income." },
  fair: { label: "Fair price", text: "Your current price is within the fair range for similar listings." },
  overpriced: { label: "Overpriced", text: "Your current price is above the fair range — guests may choose other places." },
};

function RangeBar({ range, estimate, current, formatPrice, synthetic = false }) {
  const values = [range.min, range.max, estimate, current].filter((v) => v != null);
  const lo = Math.min(...values) * 0.85;
  const hi = Math.max(...values) * 1.15;
  const pos = (v) => `${((v - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="range" aria-label={`Fair range ${formatPrice(range.min)} to ${formatPrice(range.max)}`}>
      <div className="range-track">
        <div className="range-fill" style={{ left: pos(range.min), width: `calc(${pos(range.max)} - ${pos(range.min)})` }} />
        <div className="range-marker estimate" style={{ left: pos(estimate) }} title={`Estimate ${formatPrice(estimate)}`} />
        {current != null && (
          <div className="range-marker current" style={{ left: pos(current) }} title={`Your price ${formatPrice(current)}`}>
            <span>You: {formatPrice(current)}</span>
          </div>
        )}
      </div>
      <div className="range-labels">
        <span style={{ left: pos(range.min) }}>{formatPrice(range.min)}</span>
        <span style={{ left: pos(range.max) }}>{formatPrice(range.max)}</span>
      </div>
      <p className="range-caption">{synthetic ? "Illustrative scenario range" : "Fair price range for similar listings"}</p>
    </div>
  );
}

export default function EstimateResult({ result, baseline, loading, onApply, applying }) {
  const formatPrice = (value) => formatEstimatedPrice(value, result);
  const synthetic = result.model?.name === "baku-synthetic-v1";
  const maxImpact = Math.max(...result.factors.map((f) => Math.abs(f.impact)), 1);
  const delta = baseline != null ? result.estimatedPrice - baseline : 0;
  const status = result.priceStatus && STATUS_TEXT[result.priceStatus];

  return (
    <div className={"result" + (loading ? " updating" : "")} aria-live="polite">
      <div className="result-hero">
        <div>
          <p className="eyebrow">{synthetic ? "Synthetic nightly price demo" : "Estimated nightly price"}</p>
          <div className="big-price">
            {formatPrice(result.estimatedPrice)}
            <span>/ night</span>
          </div>
          {baseline != null && delta !== 0 && (
            <p className={"delta " + (delta > 0 ? "up" : "down")}>
              {delta > 0 ? "▲" : "▼"} {formatPrice(Math.abs(delta))} compared with the saved details
            </p>
          )}
        </div>
        <div className="badges">
          <span className={"badge conf-" + result.confidence}>{capitalize(result.confidence)} confidence</span>
          {status && <span className={"badge st-" + result.priceStatus}>{status.label}</span>}
        </div>
      </div>

      <RangeBar range={result.priceRange} estimate={result.estimatedPrice} current={result.currency === "UNVERIFIED" ? null : result.currentPrice} formatPrice={formatPrice} synthetic={synthetic} />
      {status && <p className="status-text">{status.text}</p>}
      {!synthetic && !loading && result.currency !== "UNVERIFIED" && onApply && result.currentPrice !== result.estimatedPrice && (
        <button className="btn primary small" onClick={onApply} disabled={applying}>
          {applying ? "Saving…" : `Use ${formatPrice(result.estimatedPrice)} as my price`}
        </button>
      )}

      <div className="panel">
        <h3>Why this price?</h3>
        <p className="summary">{result.summary}</p>
        <ul className="factors">
          {result.factors.map((f) => (
            <li key={f.feature}>
              <span className="f-label">{f.label}</span>
              <span className="f-bar">
                <span className={f.impact >= 0 ? "pos" : "neg"}
                  style={{ width: `${(Math.abs(f.impact) / maxImpact) * 100}%` }} />
              </span>
              <span className={"f-val " + (f.impact >= 0 ? "pos" : "neg")}>
                {f.impact >= 0 ? "+" : "−"}{formatPrice(Math.abs(f.impact))}
              </span>
            </li>
          ))}
        </ul>
      </div>

      <div className="panel">
        <h3>Similar historical listings</h3>
        <p className="muted">{synthetic ? "No observed Baku rental comparables available." : "Kaggle snapshot, not live offers. Currency is unverified."}</p>
        <ul className="comparables">
          {result.comparables.map((c) => (
            <li key={c.id}>
              <div>
                <strong>{c.title}</strong>
                <p className="muted">
                  {c.city} · {c.propertyType} · {c.accommodates} guests · {c.bedrooms} bd · {c.beds} beds · {c.bathrooms} ba
                  {c.reviewScoresRating != null && ` · ★ ${c.reviewScoresRating.toFixed(2)}`}
                </p>
              </div>
              <div className="comp-right">
                <span className="price">{formatPrice(c.nightlyPrice)}</span>
                <span className="match" title="How similar this listing is to yours">{c.similarity}% match</span>
              </div>
            </li>
          ))}
        </ul>
      </div>

      <details className="panel model-input">
        <summary>{synthetic ? "Synthetic model inputs" : "Model input (Kaggle dataset columns)"}</summary>
        <table>
          <tbody>
            {Object.entries(result.modelInput).map(([column, value]) => (
              <tr key={column}>
                <th><code>{column}</code></th>
                <td>{value === null ? <span className="muted">not provided</span>
                  : Array.isArray(value) ? value.join(", ") || "—" : String(value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      <p className="model-note">{result.model.note}</p>
    </div>
  );
}
