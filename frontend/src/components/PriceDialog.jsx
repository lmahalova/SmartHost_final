import { MapPin } from "lucide-react";
import { useEffect, useState } from "react";
import { api, formatPrice } from "../api.js";
import { formatEstimatedPrice } from "../estimateCurrency.js";
import EstimateResult from "./EstimateResult.jsx";
import Facts from "./ui/Facts.jsx";
import Modal from "./ui/Modal.jsx";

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

  return (
    <Modal title={apartment.title} titleId="price-title" onClose={onClose} wide>
      <div className="listing-head">
        <span className="listing-place"><MapPin className="icon" aria-hidden />{apartment.city} · {apartment.propertyType}</span>
        <Facts {...apartment} />
      </div>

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

      {error && <div className="banner error" role="alert">{error}</div>}
      {!result && !error && <div className="skeleton tall" aria-label="Loading estimate" />}
      {result && <EstimateResult result={result} baseline={null} loading={false} onApply={null} applying={false} />}
    </Modal>
  );
}
