/** The price range as a bar, with the estimate (and, when comparable, the owner's price) marked on it. */
export default function RangeBar({ range, estimate, current, formatPrice }) {
  const values = [range.min, range.max, estimate, current].filter((v) => v != null);
  const lo = Math.min(...values) * 0.85;
  const hi = Math.max(...values) * 1.15;
  const pos = (v) => `${((v - lo) / (hi - lo)) * 100}%`;
  return (
    <div className="range" role="img" aria-label={`Price range ${formatPrice(range.min)} to ${formatPrice(range.max)}`}>
      <div className="range-track">
        <div className="range-fill" style={{ left: pos(range.min), width: `calc(${pos(range.max)} - ${pos(range.min)})` }} />
        <div className="range-marker" style={{ left: pos(estimate) }} />
        {current != null && (
          <div className="range-marker current" style={{ left: pos(current) }}><span>You: {formatPrice(current)}</span></div>
        )}
      </div>
      <div className="range-labels" aria-hidden>
        <span style={{ left: pos(range.min) }}>{formatPrice(range.min)}</span>
        <span style={{ left: pos(range.max) }}>{formatPrice(range.max)}</span>
      </div>
    </div>
  );
}
