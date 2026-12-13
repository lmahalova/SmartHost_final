import { FileText, Tag } from "lucide-react";
import { useRef, useState } from "react";
import { ApiError, api } from "../api.js";
import FeatureFields, { FEATURE_DEFAULTS, featurePayload, featuresFromApartment, validateFeatures } from "./FeatureFields.jsx";
import { Field } from "./fields.jsx";
import Modal from "./ui/Modal.jsx";

const EMPTY = { title: "", description: "", nightlyPrice: "", ...FEATURE_DEFAULTS };

// Mirrors the server rules in app/validation.py so users get instant feedback.
// The server stays the source of truth: its field errors are shown too.
function validate(f) {
  const e = validateFeatures(f);
  const title = f.title.trim();
  if (title.length < 3) e.title = "Title must contain at least 3 characters.";
  else if (title.length > 100) e.title = "Title must contain at most 100 characters.";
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
      ? {
          title: apartment.title,
          description: apartment.description || "",
          nightlyPrice: apartment.nightlyPrice ?? "",
          ...featuresFromApartment(apartment),
        }
      : EMPTY
  );
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const firstInput = useRef(null);

  const change = (key, value) => {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  };
  const onInput = (key) => (e) => change(key, e.target.value);

  async function submit(e) {
    e.preventDefault();
    const clientErrors = validate(form);
    setErrors(clientErrors);
    setFormError("");
    if (Object.keys(clientErrors).length) {
      setFormError("Please fix the highlighted fields.");
      return;
    }

    const payload = {
      title: form.title.trim(),
      ...featurePayload(form),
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

  const footer = (
    <>
      <button type="button" className="btn ghost" onClick={onClose}>Cancel</button>
      <button type="submit" className="btn primary" disabled={saving}>
        {saving ? "Saving…" : editing ? "Save changes" : "Add apartment"}
      </button>
    </>
  );

  return (
    <Modal title={editing ? "Edit apartment" : "Add an apartment"} titleId="apt-form-title" onClose={onClose}
      onSubmit={submit} footer={footer} initialFocus={firstInput}>
      {formError && <div className="banner error" role="alert">{formError}</div>}

      <fieldset className="group">
        <legend><FileText className="icon" aria-hidden />About the listing</legend>
        <Field label="Title" htmlFor="f-title" error={errors.title}>
          <input id="f-title" ref={firstInput} value={form.title} onChange={onInput("title")}
            placeholder="e.g. Sunny flat near Vondelpark" maxLength={100} />
        </Field>
        <Field label="Description (optional)" htmlFor="f-desc" error={errors.description}
          hint={`${form.description.length}/500 characters`}>
          <textarea id="f-desc" rows={3} value={form.description} onChange={onInput("description")}
            placeholder="What makes your place special?" />
        </Field>
      </fieldset>

      <FeatureFields idPrefix="f" values={form} onChange={change} errors={errors} options={options} />

      <fieldset className="group">
        <legend><Tag className="icon" aria-hidden />Price</legend>
        <Field label="Current nightly price (USD)" htmlFor="f-price" error={errors.nightlyPrice}
          hint="Optional: leave empty if you have not set a price yet.">
          <div className="input-prefix">
            <span>$</span>
            <input id="f-price" type="number" min="1" max="10000" step="1" value={form.nightlyPrice}
              onChange={onInput("nightlyPrice")} placeholder="65" />
          </div>
        </Field>
      </fieldset>
    </Modal>
  );
}
