import { Bookmark, CircleAlert, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ApiError, apartmentPayload, api } from "../api.js";
import EstimateResult from "./EstimateResult.jsx";
import SavedEstimates from "./estimate/SavedEstimates.jsx";
import FeatureFields, { FEATURE_DEFAULTS, featurePayload, featuresFromApartment, validateFeatures } from "./FeatureFields.jsx";
import EmptyState from "./ui/EmptyState.jsx";

const DEFAULTS = { ...FEATURE_DEFAULTS, city: "London", amenities: ["Wifi", "Kitchen"] };

const fromApartment = (apt) => featuresFromApartment(apt);

const DEBOUNCE_MS = 350;

/**
 * Price estimator with live what-if analysis (FR-03 … FR-07).
 * Every change in the form re-requests POST /estimates after a short pause.
 * When opened from an apartment, the estimate of its saved details is the
 * baseline, so the owner sees how much each change would add or remove.
 */
export default function Estimator({ user, options, apartment, onClearApartment, onApartmentSaved, notify }) {
  const [features, setFeatures] = useState(() => (apartment ? fromApartment(apartment) : DEFAULTS));
  const [result, setResult] = useState(null);
  const [baseline, setBaseline] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [applying, setApplying] = useState(false);
  const [saved, setSaved] = useState([]);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(null);
  const requestId = useRef(0);

  // The host's saved estimates (table price_estimates).
  useEffect(() => {
    let cancelled = false;
    api.savedEstimates(user.token).then((items) => !cancelled && setSaved(items)).catch(() => {});
    return () => { cancelled = true; };
  }, [user.token]);

  // Switching to another apartment (or back to a blank form) resets the inputs.
  useEffect(() => {
    setFeatures(apartment ? fromApartment(apartment) : DEFAULTS);
    setBaseline(null);
    if (!apartment) return;
    let cancelled = false;
    api.apartmentEstimate(user.token, apartment.id)
      .then((r) => !cancelled && setBaseline(r.estimatedPrice))
      .catch(() => {});
    return () => { cancelled = true; };
  }, [apartment, user.token]);

  // Live estimate whenever an input changes.
  useEffect(() => {
    const clientErrors = validateFeatures(features);
    if (Object.keys(clientErrors).length) {
      requestId.current++; // ignore any request still in flight
      setLoading(false);
      setResult(null);
      setError({ message: "Complete the highlighted fields to update the estimate.", fields: clientErrors });
      return;
    }
    const id = ++requestId.current;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const data = await api.estimate(user.token, featurePayload(features));
        if (id !== requestId.current) return; // a newer request is on its way
        setResult(data);
        setError(null);
      } catch (err) {
        if (id !== requestId.current) return;
        setResult(null);
        setError({ message: err.message, fields: err instanceof ApiError ? err.fieldErrors() : {} });
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [features, user.token]);

  const change = (key, value) => setFeatures((f) => ({ ...f, [key]: value }));
  // "Try it" on a suggestion adds that amenity to the form, so the what-if estimate updates.
  const tryAmenity = (a) => setFeatures((f) => (f.amenities.includes(a) ? f : { ...f, amenities: [...f.amenities, a] }));
  const changed = apartment && JSON.stringify(features) !== JSON.stringify(fromApartment(apartment));

  async function applyPrice() {
    setApplying(true);
    try {
      const saved = await api.updateApartment(user.token, apartment.id,
        { ...apartmentPayload(apartment), nightlyPrice: result.estimatedPrice });
      notify(`Nightly price of “${saved.title}” set to $${Math.round(saved.nightlyPrice)}.`);
      onApartmentSaved(saved);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setApplying(false);
    }
  }

  async function saveEstimate() {
    setSaving(true);
    try {
      const body = featurePayload(features);
      if (apartment && !changed) body.apartmentId = apartment.id;
      const item = await api.saveEstimate(user.token, body);
      setSaved((list) => [item, ...list]);
      notify("Estimate saved.");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function deleteSaved(item) {
    setDeleting(item.id);
    try {
      await api.deleteSavedEstimate(user.token, item.id);
      setSaved((list) => list.filter((x) => x.id !== item.id));
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setDeleting(null);
    }
  }

  const fieldErr = error?.fields || {};

  return (
    <section aria-labelledby="estimator-title">
      <div className="page-head">
        <div>
          <h1 id="estimator-title">Price estimator</h1>
          <p>Describe the apartment. Every change updates the fair price, so you can try ideas before you list.</p>
        </div>
        <button type="button" className="btn primary" onClick={saveEstimate} disabled={!result || loading || saving || Boolean(error)}>
          <Bookmark className="icon" aria-hidden /> {saving ? "Saving…" : "Save estimate"}
        </button>
      </div>

      {apartment && (
        <div className="context-bar">
          <span>Estimating <strong>{apartment.title}</strong>{changed && " · what-if changes are not saved"}</span>
          <span className="actions">
            {changed && (
              <button type="button" className="btn ghost small" onClick={() => setFeatures(fromApartment(apartment))}>
                <RotateCcw className="icon" aria-hidden /> Reset to saved
              </button>
            )}
            <button type="button" className="btn small" onClick={onClearApartment}>New estimate</button>
          </span>
        </div>
      )}

      <div className="estimator">
        <div className="estimator-side">
          <form className="estimator-form card" onSubmit={(e) => e.preventDefault()} noValidate aria-label="Apartment details">
            <FeatureFields idPrefix="e" values={features} onChange={change} errors={fieldErr} options={options} />
          </form>
          <SavedEstimates items={saved} onDelete={deleteSaved} deleting={deleting} />
        </div>

        <div className="estimator-result">
          {error && !result && (
            <EmptyState icon={CircleAlert} role="alert" title="No estimate yet" text={error.message} />
          )}
          {error && result && <div className="banner error" role="alert">{error.message}</div>}
          {!result && !error && <div className="skeleton tall" aria-label="Loading estimate" />}
          {result && (
            <EstimateResult
              result={result}
              baseline={apartment && features.city === apartment.city ? baseline : null}
              loading={loading}
              onApply={apartment && !changed ? applyPrice : null}
              applying={applying}
              onTryAmenity={tryAmenity}
            />
          )}
        </div>
      </div>
    </section>
  );
}
