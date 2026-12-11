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

  return (
    <div className={"result card" + (loading ? " updating" : "")} aria-live="polite" aria-busy={loading}>
      <PriceHero result={result} formatPrice={formatPrice} delta={delta} onApply={onApply} applying={applying} loading={loading} />
      <FactorList result={result} formatPrice={formatPrice} />
      <Suggestions suggestions={result.suggestions} formatPrice={formatPrice} onTryAmenity={onTryAmenity} />
      <ComparableList comparables={result.comparables} formatPrice={formatPrice} />
    </div>
  );
}
