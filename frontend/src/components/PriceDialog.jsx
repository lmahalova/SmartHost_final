import { formatEstimatedPrice } from "../estimateCurrency.js";
import { useEffect, useState } from "react";
import { api, formatPrice } from "../api.js";
import EstimateResult from "./EstimateResult.jsx";

/**
 * Read-only view for users (guests): a property's listed price next to its
 * estimated fair price, with the explanation and similar listings.
 * Uses GET /apartments/{id}/estimate, which users may call for any apartment.
 */
export default function PriceDialog({ token, apartment, onClose }) {
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    api.apartmentEstimate(token, apartment.id)
      .then((r) => !cancelled && setResult(r))
      .catch((err) => !cancelled && setError(err.message));
    return () => { cancelled = true; };
  }, [token, apartment.id]);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal wide" role="dialog" aria-modal="true" aria-labelledby="price-title">
        <header className="modal-head">
          <h2 id="price-title">{apartment.title}</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">×</button>
        </header>
        <div className="modal-body">
          <p className="listing-head">
            <span>📍 {apartment.city}</span>
            <span>{apartment.propertyType}</span>
            <span>{apartment.accommodates} guests · {apartment.bedrooms} bd · {apartment.beds} beds · {apartment.bathrooms} ba</span>
          </p>

          <div className="price-compare">
            <div>
              <span>Listed price</span>
              <strong>{formatPrice(apartment.nightlyPrice)}</strong>
              {apartment.nightlyPrice == null && <span>The host has not set a price yet.</span>}
            </div>
            <div>
              <span>Estimated fair price</span>
              <strong>{result ? formatEstimatedPrice(result.estimatedPrice, result) : "…"}</strong>
            </div>
          </div>

          {error && <div className="banner error">{error}</div>}
          {!result && !error && <div className="card result skeleton tall" aria-label="Loading estimate" />}
          {result && <EstimateResult result={result} baseline={null} loading={false} onApply={null} applying={false} />}
        </div>
      </div>
    </div>
  );
}
