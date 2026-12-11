import { Lightbulb } from "lucide-react";

/** FR-07: the model's what-if suggestions, for hosts, who can try each one in the estimator. */
export default function Suggestions({ suggestions, formatPrice, onTryAmenity }) {
  if (!onTryAmenity || !suggestions?.length) return null;
  return (
    <section className="section" aria-labelledby="earn-title">
      <h3 id="earn-title">How to earn more</h3>
      <p className="muted small">What the model predicts if you added one amenity. Model estimates, not guaranteed earnings.</p>
      <ul className="suggestions">
        {suggestions.map((s) => (
          <li key={s.amenity}>
            <Lightbulb className="icon" aria-hidden />
            <span>Add <strong>{s.label}</strong></span>
            <span className="gain">+{formatPrice(s.estimatedIncrease)} / night</span>
            <button type="button" className="btn ghost small" onClick={() => onTryAmenity(s.amenity)}
              aria-label={`Try adding ${s.label}`}>Try it</button>
          </li>
        ))}
      </ul>
    </section>
  );
}
