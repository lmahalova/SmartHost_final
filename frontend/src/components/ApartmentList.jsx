import { useCallback, useEffect, useState } from "react";
import { api, formatPrice } from "../api.js";
import ApartmentForm from "./ApartmentForm.jsx";
import { capitalize } from "./fields.jsx";

export default function ApartmentList({ user, options, onEstimate, notify }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [status, setStatus] = useState("loading"); // loading | ready | error
  const [error, setError] = useState("");
  const [filters, setFilters] = useState({ city: "", propertyType: "" });
  const [cityInput, setCityInput] = useState("");
  const [editing, setEditing] = useState(null); // null | "new" | apartment
  const [confirmId, setConfirmId] = useState(null);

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

  const clearFilters = () => { setCityInput(""); setFilters({ city: "", propertyType: "" }); };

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

  const isAdmin = user.role === "Admin";
  const filtered = filters.city || filters.propertyType;

  return (
    <section>
      <div className="section-head">
        <div>
          <h1>{isAdmin ? "All apartments" : "My apartments"}</h1>
          <p className="muted">
            {isAdmin ? "As an administrator you can see and manage every host's listings." :
              "Manage your listings and check whether their prices are fair."}
          </p>
        </div>
        <button className="btn primary" onClick={() => setEditing("new")}>+ Add apartment</button>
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
          aria-label="Filter by property type"
          value={filters.propertyType}
          onChange={(e) => setFilters((f) => ({ ...f, propertyType: e.target.value }))}
        >
          <option value="">All property types</option>
          {(options?.propertyTypes || []).map((t) => <option key={t} value={t}>{capitalize(t)}</option>)}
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
          <p className="muted">{filtered ? "Try a different city or property type." :
            "Add your first apartment to get a price estimate."}</p>
          {!filtered && <button className="btn primary" onClick={() => setEditing("new")}>Add apartment</button>}
        </div>
      )}

      {items.length > 0 && status !== "error" && (
        <div className={"card-grid" + (status === "loading" ? " dim" : "")}>
          {items.map((apt) => (
            <article key={apt.id} className="apt-card">
              <div className="apt-top">
                <span className={"type-badge " + apt.propertyType}>{capitalize(apt.propertyType)}</span>
                {isAdmin && <span className="owner">owner: {apt.ownerId}</span>}
              </div>
              <h3>{apt.title}</h3>
              <p className="muted loc">📍 {apt.city}</p>
              <ul className="facts">
                <li>{apt.guests} guest{apt.guests === 1 ? "" : "s"}</li>
                <li>{apt.bedrooms === 0 ? "Studio" : `${apt.bedrooms} bedroom${apt.bedrooms === 1 ? "" : "s"}`}</li>
                <li>{apt.bathrooms} bath{apt.bathrooms === 1 ? "" : "s"}</li>
              </ul>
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
                {confirmId === apt.id ? (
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
    </section>
  );
}
