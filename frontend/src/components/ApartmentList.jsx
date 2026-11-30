import { useCallback, useEffect, useState } from "react";
import { api, formatPrice } from "../api.js";
import ApartmentForm from "./ApartmentForm.jsx";
import PriceDialog from "./PriceDialog.jsx";

const NO_FILTERS = { city: "", roomType: "", propertyType: "" };
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const roomClass = (roomType) => (roomType || "").toLowerCase().split(" ")[0]; // entire | private | shared | hotel

export default function ApartmentList({ user, options, onEstimate, notify }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState("loading"); // loading | ready | error
  const [error, setError] = useState("");
  const [filters, setFilters] = useState(NO_FILTERS);
  const [cityInput, setCityInput] = useState("");
  const [editing, setEditing] = useState(null); // null | "new" | apartment
  const [confirmId, setConfirmId] = useState(null);
  const [viewing, setViewing] = useState(null); // apartment whose price a user is viewing

  const load = useCallback(async () => {
    setStatus("loading");
    try {
      const res = await api.listApartments(user.token, filters);
      setItems(res.data);
      setTotal(res.meta.total);
      setStatus("ready");
    } catch (err) {
      setError(err.message);
      setStatus("error");
    }
  }, [user.token, filters]);

  useEffect(() => { load(); }, [load]);

  // Apply the city filter only after the user stops typing.
  useEffect(() => {
    const t = setTimeout(() => setFilters((f) => (f.city === cityInput.trim() ? f : { ...f, city: cityInput.trim() })), 300);
    return () => clearTimeout(t);
  }, [cityInput]);

  const clearFilters = () => { setCityInput(""); setFilters(NO_FILTERS); };

  async function remove(apt) {
    try {
      await api.deleteApartment(user.token, apt.id);
      notify(`“${apt.title}” was deleted.`);
      setConfirmId(null);
      load();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  function saved(apt, action) {
    setEditing(null);
    notify(`“${apt.title}” was ${action}.`);
    load();
  }

  const isAdmin = user.role === "admin";
  const readOnly = user.role === "user"; // users (guests) browse everything but change nothing
  const filtered = filters.city || filters.roomType || filters.propertyType;
  const heading = isAdmin ? "All apartments" : readOnly ? "Browse apartments" : "My apartments";
  const intro = isAdmin ? "As an administrator you can see and manage every host's listings."
    : readOnly ? "Compare each property's price with its estimated fair price."
      : "Manage your listings and check whether their prices are fair.";

  return (
    <section>
      <div className="section-head">
        <div>
          <h1>{heading}</h1>
          <p className="muted">{intro}</p>
        </div>
        {!readOnly && <button className="btn primary" onClick={() => setEditing("new")}>+ Add apartment</button>}
      </div>

      <div className="toolbar">
        <input
          aria-label="Filter by city"
          placeholder="Filter by city…"
          list="filter-cities"
          value={cityInput}
          onChange={(e) => setCityInput(e.target.value)}
        />
        <datalist id="filter-cities">
          {(options?.cities || []).map((c) => <option key={c} value={c} />)}
        </datalist>
        <select
          aria-label="Filter by room type"
          value={filters.roomType}
          onChange={(e) => setFilters((f) => ({ ...f, roomType: e.target.value }))}
        >
          <option value="">All room types</option>
          {(options?.roomTypes || []).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <select
          aria-label="Filter by property type"
          value={filters.propertyType}
          onChange={(e) => setFilters((f) => ({ ...f, propertyType: e.target.value }))}
        >
          <option value="">All property types</option>
          {(options?.propertyTypes || []).map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        {filtered && (
          <button className="btn ghost small" onClick={clearFilters}>Clear filters</button>
        )}
        <span className="muted count">{status === "ready" && `${total} apartment${total === 1 ? "" : "s"}`}</span>
      </div>

      {status === "loading" && items.length === 0 && (
        <div className="card-grid">{[0, 1, 2].map((i) => <div key={i} className="apt-card skeleton" />)}</div>
      )}

      {status === "error" && (
        <div className="empty">
          <p>{error}</p>
          <button className="btn" onClick={load}>Try again</button>
        </div>
      )}

      {status !== "error" && status !== "loading" && items.length === 0 && (
        <div className="empty">
          <div className="empty-icon" aria-hidden>🏠</div>
          <h3>{filtered ? "No apartments match these filters" : "No apartments yet"}</h3>
          <p className="muted">{filtered ? "Try a different city or property type." : readOnly
            ? "No host has listed a property yet." : "Add your first apartment to get a price estimate."}</p>
          {!filtered && !readOnly && <button className="btn primary" onClick={() => setEditing("new")}>Add apartment</button>}
        </div>
      )}

      {items.length > 0 && status !== "error" && (
        <div className={"card-grid" + (status === "loading" ? " dim" : "")}>
          {items.map((apt) => (
            <article key={apt.id} className="apt-card">
              <div className="apt-top">
                <span className={"type-badge " + roomClass(apt.roomType)}>{apt.roomType}</span>
                {isAdmin && <span className="owner">owner: {apt.ownerId}</span>}
              </div>
              <h3>{apt.title}</h3>
              <p className="muted loc">📍 {apt.city} · {apt.propertyType}</p>
              <ul className="facts">
                <li>{plural(apt.accommodates, "guest")}</li>
                <li>{apt.bedrooms === 0 ? "Studio" : plural(apt.bedrooms, "bedroom")}</li>
                <li>{plural(apt.beds, "bed")}</li>
                <li>{plural(apt.bathrooms, "bath")}</li>
              </ul>
              {(apt.hostIsSuperhost || apt.numberOfReviews > 0) && (
                <p className="host-line">
                  {apt.hostIsSuperhost && <span className="superhost">★ Superhost</span>}
                  {apt.numberOfReviews > 0 && (
                    <span className="muted">
                      {apt.reviewScoresRating != null && `${apt.reviewScoresRating.toFixed(2)} · `}
                      {plural(apt.numberOfReviews, "review")}
                    </span>
                  )}
                </p>
              )}
              {apt.amenities.length > 0 && (
                <div className="mini-chips">
                  {apt.amenities.slice(0, 4).map((a) => (
                    <span key={a}>{options?.amenities.find((o) => o.value === a)?.label || a}</span>
                  ))}
                  {apt.amenities.length > 4 && <span>+{apt.amenities.length - 4}</span>}
                </div>
              )}
              <div className="apt-foot">
                <div>
                  <span className="price">{formatPrice(apt.nightlyPrice)}</span>
                  {apt.nightlyPrice != null ? <span className="muted"> / night</span> : <span className="muted"> no price set</span>}
                </div>
                {readOnly ? (
                  <div className="actions">
                    <button className="btn primary small" onClick={() => setViewing(apt)}>View price</button>
                  </div>
                ) : confirmId === apt.id ? (
                  <div className="actions">
                    <span className="muted small-text">Delete?</span>
                    <button className="btn danger small" onClick={() => remove(apt)}>Yes</button>
                    <button className="btn ghost small" onClick={() => setConfirmId(null)}>No</button>
                  </div>
                ) : (
                  <div className="actions">
                    <button className="btn ghost small" onClick={() => setEditing(apt)} aria-label={`Edit ${apt.title}`}>Edit</button>
                    <button className="btn ghost small" onClick={() => setConfirmId(apt.id)} aria-label={`Delete ${apt.title}`}>Delete</button>
                    <button className="btn primary small" onClick={() => onEstimate(apt)}>Estimate</button>
                  </div>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      {editing && (
        <ApartmentForm
          token={user.token}
          options={options}
          apartment={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={saved}
        />
      )}

      {viewing && <PriceDialog token={user.token} apartment={viewing} onClose={() => setViewing(null)} />}
    </section>
  );
}
