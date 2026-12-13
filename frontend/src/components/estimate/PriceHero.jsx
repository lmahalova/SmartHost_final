import { TrendingDown, TrendingUp } from "lucide-react";
import RangeBar from "./RangeBar.jsx";

// Used only when the API returns a price status. It is null while the dataset currency is
// unverified (the backend then refuses to compare a USD price with the estimate).
const STATUS = {
  underpriced: { tone: "warn", text: "Below similar places: you may be leaving money on the table." },
  fair: { tone: "ok", text: "Fair for this area." },
  overpriced: { tone: "bad", text: "Above similar places: guests may choose others." },
};

/** The answer first: the price, one sentence of verdict, then the range. */
export default function PriceHero({ result, formatPrice, delta, onApply, applying, loading }) {
  const status = result.priceStatus && STATUS[result.priceStatus];
  const city = result.input?.city;
  const comparableCount = result.comparables.length;
  return (
    <div className="price-hero">
      <p className="eyebrow">Fair nightly price</p>
      <p className="big-price">{formatPrice(result.estimatedPrice)}<span>/ night</span></p>
      {status
        ? <p className={"verdict " + status.tone}>{status.text}</p>
        : <p className="verdict">Similar places{city ? ` in ${city}` : ""}: {formatPrice(result.priceRange.min)} – {formatPrice(result.priceRange.max)}</p>}
      {delta != null && delta !== 0 && (
        <p className={"delta " + (delta > 0 ? "up" : "down")}>
          {delta > 0 ? <TrendingUp className="icon" aria-hidden /> : <TrendingDown className="icon" aria-hidden />}
          {formatPrice(Math.abs(delta))} {delta > 0 ? "more" : "less"} than with the saved details
        </p>
      )}
      <RangeBar range={result.priceRange} estimate={result.estimatedPrice}
        current={result.currency === "UNVERIFIED" ? null : result.currentPrice} formatPrice={formatPrice} />
      <p className="hero-meta">
        {result.confidence.charAt(0).toUpperCase() + result.confidence.slice(1)} confidence
        {comparableCount ? ` · compared with ${comparableCount} similar listings` : " · model estimate only"}
      </p>
      {!loading && result.currency !== "UNVERIFIED" && onApply && result.currentPrice !== result.estimatedPrice && (
        <div className="hero-actions">
          <button type="button" className="btn primary" onClick={onApply} disabled={applying}>
            {applying ? "Saving…" : `Use ${formatPrice(result.estimatedPrice)} as my price`}
          </button>
        </div>
      )}
    </div>
  );
}
