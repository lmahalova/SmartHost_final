import { formatEstimatedPrice } from "../estimateCurrency.js";
import ComparableList from "./estimate/ComparableList.jsx";
import FactorList from "./estimate/FactorList.jsx";
import PriceHero from "./estimate/PriceHero.jsx";
import Suggestions from "./estimate/Suggestions.jsx";

/**
 * The estimate, read like an answer: price and verdict, why, how to earn more (hosts),
 * similar places, then the collapsed details for reviewers.
 */
export default function EstimateResult({ result, baseline, loading, onApply, applying, onTryAmenity }) {
  const formatPrice = (value) => formatEstimatedPrice(value, result);
  const delta = baseline != null ? result.estimatedPrice - baseline : null;

  if (result.model?.name === "baku-synthetic-v1") {
    const range = result.priceRange;
    const width = Math.max(range.max - range.min, 1);
    const position = Math.max(0, Math.min(100, (result.estimatedPrice - range.min) / width * 100));
    const factors = result.factors || [];
    const maxImpact = Math.max(1, ...factors.map((f) => Math.abs(f.impact)));
    return (
      <div className={"result card" + (loading ? " updating" : "")} aria-live="polite" aria-busy={loading}
        style={{ padding: 24 }}>
        <div style={{ display: "grid", gap: 10 }}>
          <p className="muted" style={{ margin: 0, fontWeight: 600 }}>Estimated nightly price</p>
          <div className="big-price">{formatPrice(result.estimatedPrice)} <span>/ night</span></div>
          <p style={{ margin: 0 }}>Estimated range: {formatPrice(range.min)} – {formatPrice(range.max)}</p>
          <div aria-label={`Illustrative range ${formatPrice(range.min)} to ${formatPrice(range.max)}`} style={{ margin: "14px 0 6px" }}>
            <div style={{ height: 8, borderRadius: 8, background: "#eee9e1", position: "relative" }}>
              <div style={{ position: "absolute", inset: "0 10%", border: "1px solid #0d766e", background: "#dcece7", borderRadius: 8 }} />
              <span style={{ position: "absolute", top: "50%", left: `${10 + position * .8}%`, transform: "translate(-50%, -50%)", width: 16, height: 16, borderRadius: "50%", background: "#0d766e", border: "3px solid white", boxShadow: "0 0 0 1px #0d766e" }} />
            </div>
            <div className="muted" style={{ display: "flex", justifyContent: "space-between", padding: "8px 10% 0", fontSize: 14 }}>
              <span>{formatPrice(range.min)}</span><span>{formatPrice(range.max)}</span>
            </div>
          </div>
        </div>
        <section style={{ marginTop: 40 }}>
          <h3>Why this price?</h3>
          <p className="muted">The estimate reflects apartment size, guest capacity and selected amenities. Amenity effects are illustrative.</p>
          {factors.map((f) => (
            <div key={f.feature} style={{ display: "grid", gridTemplateColumns: "minmax(90px, 1fr) minmax(50px, 1.3fr) auto", gap: 12, alignItems: "center", padding: "9px 0", borderBottom: "1px solid #eee9e1" }}>
              <span>{f.label.replace(/ \(simulated effect\)$/, "")}</span>
              <span style={{ height: 6, borderRadius: 6, background: "#eee9e1", overflow: "hidden" }}>
                <span style={{ display: "block", height: "100%", borderRadius: 6, width: `${Math.abs(f.impact) / maxImpact * 100}%`, background: f.impact >= 0 ? "#0d766e" : "#b91c1c" }} />
              </span>
              <strong style={{ color: f.impact >= 0 ? "#0d766e" : "#b91c1c" }}>{f.impact >= 0 ? "+" : "−"}{formatPrice(Math.abs(f.impact))}</strong>
            </div>
          ))}
        </section>
        <section style={{ marginTop: 28 }}>
          <h3>Similar listings</h3>
          <p className="muted">No verified local rental listings available yet.</p>
        </section>
      </div>
    );
  }

  return (
    <div className={"result card" + (loading ? " updating" : "")} aria-live="polite" aria-busy={loading}>
      <PriceHero result={result} formatPrice={formatPrice} delta={delta} onApply={onApply} applying={applying} loading={loading} />
      <FactorList result={result} formatPrice={formatPrice} />
      <Suggestions suggestions={result.suggestions} formatPrice={formatPrice} onTryAmenity={onTryAmenity} />
      <ComparableList comparables={result.comparables} formatPrice={formatPrice} />
    </div>
  );
}
