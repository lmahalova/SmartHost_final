import { CircleAlert, Home, Plus, SearchX } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "../api.js";
import ApartmentForm from "./ApartmentForm.jsx";
import FilterBar from "./FilterBar.jsx";
import ListingCard from "./ListingCard.jsx";
import PriceDialog from "./PriceDialog.jsx";
import EmptyState from "./ui/EmptyState.jsx";

const NO_FILTERS = { city: "", roomType: "", propertyType: "" };

/** Loads the apartments the user may see and owns the list's actions; layout lives in FilterBar / ListingCard. */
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
  const heading = isAdmin ? "All apartments" : readOnly ? "Find a place" : "My apartments";
  const intro = isAdmin ? "Every host's listings, with full control."
    : readOnly ? "Browse places and compare each listed price with its estimated fair price."
      : "Your listings. Open an estimate to see the fair nightly price and what drives it.";
  const addButton = (
    <button type="button" className="btn primary" onClick={() => setEditing("new")}>
      <Plus className="icon" aria-hidden /> Add apartment
    </button>
  );

  return (
    <section aria-labelledby="list-title">
      <div className="page-head">
        <div>
          <h1 id="list-title">{heading}</h1>
          <p>{intro}</p>
        </div>
        {!readOnly && addButton}
      </div>

      <FilterBar options={options} city={cityInput} onCityChange={setCityInput} filters={filters}
        onFilterChange={(key, value) => setFilters((f) => ({ ...f, [key]: value }))} onClear={clearFilters} />
      <p className="result-count" aria-live="polite">
        {status === "ready" && `${total} ${total === 1 ? "place" : "places"}${filtered ? " match your filters" : ""}`}
      </p>

      {status === "loading" && items.length === 0 && (
        <div className="card-grid" aria-label="Loading apartments">
          {[0, 1, 2].map((i) => <div key={i} className="skeleton listing" />)}
        </div>
      )}

      {status === "error" && (
        <EmptyState icon={CircleAlert} role="alert" title="We couldn't load the apartments" text={error}
          action={<button type="button" className="btn primary" onClick={load}>Try again</button>} />
      )}

      {status === "ready" && items.length === 0 && (filtered ? (
        <EmptyState icon={SearchX} title="No places match these filters" text="Try another city or property type."
          action={<button type="button" className="btn" onClick={clearFilters}>Clear filters</button>} />
      ) : (
        <EmptyState icon={Home} title={readOnly ? "No places listed yet" : "List your first apartment"}
          text={readOnly ? "When hosts add apartments, they appear here." : "Add an apartment to get its fair nightly price."}
          action={!readOnly && addButton} />
      ))}

      {items.length > 0 && status !== "error" && (
        <div className={"card-grid" + (status === "loading" ? " dim" : "")}>
          {items.map((apt) => (
            <ListingCard key={apt.id} apt={apt} showOwner={isAdmin}
              mode={readOnly ? "browse" : confirmId === apt.id ? "confirm-delete" : "manage"}
              onView={() => setViewing(apt)} onEstimate={() => onEstimate(apt)} onEdit={() => setEditing(apt)}
              onAskDelete={() => setConfirmId(apt.id)} onDelete={() => remove(apt)} onCancelDelete={() => setConfirmId(null)} />
          ))}
        </div>
      )}

      {editing && (
        <ApartmentForm token={user.token} options={options} apartment={editing === "new" ? null : editing}
          onClose={() => setEditing(null)} onSaved={saved} />
      )}

      {viewing && <PriceDialog token={user.token} apartment={viewing} onClose={() => setViewing(null)} />}
    </section>
  );
}
