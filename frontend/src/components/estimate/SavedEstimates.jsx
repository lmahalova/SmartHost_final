import { Trash2 } from "lucide-react";
import { formatEstimatedPrice } from "../../estimateCurrency.js";

const SEASON_LABELS = { low: "low season", mid: "mid season", high: "high season" };

function describe(item) {
  const i = item.input;
  const rooms = i.bedrooms === 0 ? "studio" : `${i.bedrooms} bedroom${i.bedrooms === 1 ? "" : "s"}`;
  return `${i.city} · ${i.propertyType} · ${rooms} · ${i.accommodates} guests · ${SEASON_LABELS[item.season] || item.season}`;
}

/** The host's saved estimates (GET /saved-estimates), newest first. */
export default function SavedEstimates({ items, onDelete, deleting }) {
  return (
    <section className="card section saved-estimates" aria-labelledby="saved-title">
      <h3 id="saved-title">Saved estimates</h3>
      {items.length === 0 ? (
        <p className="muted">Nothing saved yet. Press “Save estimate” to keep a price you want to come back to.</p>
      ) : (
        <ul>
          {items.map((item) => (
            <li key={item.id}>
              <div className="grow">
                <strong>{formatEstimatedPrice(item.estimatedPrice, item)}</strong>
                <span className="muted"> / night · range {formatEstimatedPrice(item.priceRange.min, item)} – {formatEstimatedPrice(item.priceRange.max, item)}</span>
                <div className="muted small-text">{describe(item)} · saved {new Date(item.createdAt).toLocaleString()}</div>
              </div>
              <button type="button" className="btn ghost icon-only small" aria-label="Delete saved estimate"
                disabled={deleting === item.id} onClick={() => onDelete(item)}>
                <Trash2 className="icon" aria-hidden />
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
