import { useEffect, useRef, useState } from "react";
import { ApiError, apartmentPayload, api } from "../api.js";
import { AmenityPicker, Field, Stepper, capitalize } from "./fields.jsx";

const EMPTY = {
  title: "", city: "", propertyType: "apartment", guests: 2, bedrooms: 1, bathrooms: 1,
  amenities: ["wifi"], description: "", nightlyPrice: "",
};

// Mirrors the server rules in app/validation.py so users get instant feedback.
// The server stays the source of truth: its field errors are shown too.
function validate(f) {
  const e = {};
  const title = f.title.trim();
  if (title.length < 3) e.title = "Title must contain at least 3 characters.";
  else if (title.length > 100) e.title = "Title must contain at most 100 characters.";
  const city = f.city.trim();
  if (city.length < 2) e.city = "City must contain at least 2 characters.";
  else if (city.length > 60) e.city = "City must contain at most 60 characters.";
  if (f.description.length > 500) e.description = "Description must contain at most 500 characters.";
  if (f.nightlyPrice !== "") {
    const p = Number(f.nightlyPrice);
    if (!Number.isFinite(p) || p < 1 || p > 10000) e.nightlyPrice = "Nightly price must be between 1 and 10000.";
  }
  return e;
}

export default function ApartmentForm({ token, options, apartment, onClose, onSaved }) {
  const editing = Boolean(apartment);
  const [form, setForm] = useState(() =>
    editing
      ? { ...apartmentPayload(apartment), description: apartment.description || "", nightlyPrice: apartment.nightlyPrice ?? "" }
      : EMPTY
  );
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const firstInput = useRef(null);

  useEffect(() => {
    firstInput.current?.focus();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const set = (key) => (value) => {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  };
  const onInput = (key) => (e) => set(key)(e.target.value);

  async function submit(e) {
    e.preventDefault();
    const clientErrors = validate(form);
    setErrors(clientErrors);
    setFormError("");
    if (Object.keys(clientErrors).length) return;

    const payload = {
      ...form,
      title: form.title.trim(),
      city: form.city.trim(),
      description: form.description.trim() || null,
      nightlyPrice: form.nightlyPrice === "" ? null : Number(form.nightlyPrice),
    };
    setSaving(true);
    try {
      const saved = editing
        ? await api.updateApartment(token, apartment.id, payload)
        : await api.createApartment(token, payload);
      onSaved(saved, editing ? "updated" : "created");
    } catch (err) {
      if (err instanceof ApiError && err.code === "VALIDATION_ERROR") {
        setErrors(err.fieldErrors());
        setFormError("Please fix the highlighted fields.");
      } else if (err instanceof ApiError && err.code === "CONFLICT") {
        setErrors({ title: err.message });
      } else {
        setFormError(err.message);
      }
    } finally {
      setSaving(false);
    }
  }

  const amenityOptions = options?.amenities || [];
  const types = options?.propertyTypes || ["apartment", "studio", "house", "loft"];

  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <form className="modal" onSubmit={submit} noValidate aria-labelledby="apt-form-title">
        <header className="modal-head">
          <h2 id="apt-form-title">{editing ? "Edit apartment" : "Add a new apartment"}</h2>
          <button type="button" className="icon-btn" onClick={onClose} aria-label="Close">×</button>
        </header>

        <div className="modal-body">
          {formError && <div className="banner error">{formError}</div>}

          <Field label="Title" htmlFor="f-title" error={errors.title}>
            <input id="f-title" ref={firstInput} value={form.title} onChange={onInput("title")}
              placeholder="e.g. Sunny flat near Fountain Square" maxLength={100} />
          </Field>

          <div className="grid-2">
            <Field label="City" htmlFor="f-city" error={errors.city}>
              <input id="f-city" list="city-list" value={form.city} onChange={onInput("city")} placeholder="Baku" />
              <datalist id="city-list">
                {(options?.cities || []).map((c) => <option key={c} value={c} />)}
              </datalist>
            </Field>
            <Field label="Property type" htmlFor="f-type" error={errors.propertyType}>
              <select id="f-type" value={form.propertyType} onChange={onInput("propertyType")}>
                {types.map((t) => <option key={t} value={t}>{capitalize(t)}</option>)}
              </select>
            </Field>
          </div>

          <div className="grid-3">
            <Field label="Guests" error={errors.guests}>
              <Stepper label="guests" value={form.guests} min={1} max={16} onChange={set("guests")} />
            </Field>
            <Field label="Bedrooms" error={errors.bedrooms}>
              <Stepper label="bedrooms" value={form.bedrooms} min={0} max={10} onChange={set("bedrooms")} />
            </Field>
            <Field label="Bathrooms" error={errors.bathrooms}>
              <Stepper label="bathrooms" value={form.bathrooms} min={1} max={10} onChange={set("bathrooms")} />
            </Field>
          </div>

          <Field label="Amenities" error={errors.amenities}>
            <AmenityPicker options={amenityOptions} value={form.amenities} onChange={set("amenities")} />
          </Field>

          <Field label="Current nightly price (USD)" htmlFor="f-price" error={errors.nightlyPrice}
            hint="Optional — leave empty if you have not set a price yet.">
            <div className="input-prefix">
              <span>$</span>
              <input id="f-price" type="number" min="1" max="10000" step="1" value={form.nightlyPrice}
                onChange={onInput("nightlyPrice")} placeholder="65" />
            </div>
          </Field>

          <Field label="Description" htmlFor="f-desc" error={errors.description}
            hint={`${form.description.length}/500 characters`}>
            <textarea id="f-desc" rows={3} value={form.description} onChange={onInput("description")}
              placeholder="What makes your place special?" />
          </Field>
        </div>

        <footer className="modal-foot">
          <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn primary" disabled={saving}>
            {saving ? "Saving…" : editing ? "Save changes" : "Add apartment"}
          </button>
        </footer>
      </form>
    </div>
  );
}
