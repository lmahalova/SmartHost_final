import ListingArt from "../ui/ListingArt.jsx";

/** Similar historical listings, as mini listing cards. */
export default function ComparableList({ comparables, formatPrice }) {
  return (
    <section className="section" aria-labelledby="similar-title">
      <h3 id="similar-title">Similar places</h3>
      {comparables.length === 0 ? (
        <p className="muted">
          Similar listings aren't available on this server yet, so the price comes from the model alone,
          with a simple ±20% range.
        </p>
      ) : (
        <ul className="comparables">
          {comparables.map((c) => (
            <li key={c.id} className="comparable">
              <ListingArt id={c.id} propertyType={c.propertyType} roomType={c.roomType} small />
              <div className="comparable-text">
                <strong title={c.title}>{c.title}</strong>
                <p>{c.accommodates} guests · {c.bedrooms} bd · {c.beds} beds · {c.bathrooms} ba</p>
              </div>
              <div className="comparable-price">
                <strong>{formatPrice(c.nightlyPrice)}</strong>
                <span className="muted">{c.similarity}% match</span>
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
