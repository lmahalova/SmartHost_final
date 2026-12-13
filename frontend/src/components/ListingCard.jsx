import { MapPin, Pencil, Trash2 } from "lucide-react";
import { formatPrice } from "../api.js";
import Facts from "./ui/Facts.jsx";
import ListingArt from "./ui/ListingArt.jsx";

/**
 * One apartment, shown like a listing: illustration, title, place, icon facts, and the price.
 * Presentation only: every action is a callback from ApartmentList.
 * `mode` is "manage" (host / admin), "browse" (user) or "confirm-delete".
 */
export default function ListingCard({ apt, mode, showOwner, onEstimate, onView, onEdit, onAskDelete, onDelete, onCancelDelete }) {
  return (
    <article className="listing card" aria-labelledby={`apt-${apt.id}`}>
      <ListingArt id={apt.id} propertyType={apt.propertyType} roomType={apt.roomType} />
      <div className="listing-body">
        <h3 id={`apt-${apt.id}`} className="listing-title">{apt.title}</h3>
        <p className="listing-place"><MapPin className="icon" aria-hidden />{apt.city} · {apt.propertyType}</p>
        {showOwner && <p className="listing-owner">Owner: {apt.ownerId}</p>}
        <Facts {...apt} />
      </div>

      <div className="listing-foot">
        <div>
          <p className="listing-price">
            {formatPrice(apt.nightlyPrice)}{apt.nightlyPrice != null && <span> / night</span>}
          </p>
          <p className="listing-status">{apt.nightlyPrice == null ? "No price set yet" : "Listed price"}</p>
        </div>

        {mode === "browse" && (
          <button type="button" className="btn primary small" onClick={onView}>View fair price</button>
        )}
        {mode === "manage" && (
          <div className="actions">
            <button type="button" className="btn ghost icon-only small" onClick={onEdit} aria-label={`Edit ${apt.title}`}>
              <Pencil className="icon" aria-hidden />
            </button>
            <button type="button" className="btn ghost icon-only small" onClick={onAskDelete} aria-label={`Delete ${apt.title}`}>
              <Trash2 className="icon" aria-hidden />
            </button>
            <button type="button" className="btn primary small" onClick={onEstimate}>Estimate</button>
          </div>
        )}
        {mode === "confirm-delete" && (
          <div className="actions" role="group" aria-label={`Delete ${apt.title}?`}>
            <span className="small">Delete?</span>
            <button type="button" className="btn danger small" onClick={onDelete}>Delete</button>
            <button type="button" className="btn ghost small" onClick={onCancelDelete} autoFocus>Keep</button>
          </div>
        )}
      </div>
    </article>
  );
}
