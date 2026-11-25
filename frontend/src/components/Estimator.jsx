import { useEffect, useRef, useState } from "react";
import { ApiError, apartmentPayload, api } from "../api.js";
import EstimateResult from "./EstimateResult.jsx";
import FeatureFields, { FEATURE_DEFAULTS, featurePayload, featuresFromApartment, validateFeatures } from "./FeatureFields.jsx";
import { Field, Segmented, capitalize } from "./fields.jsx";

const DEFAULTS = {
  ...FEATURE_DEFAULTS, city: "Baku", amenities: ["Wifi", "Kitchen"], season: "mid", nightlyPrice: "",
};

const fromApartment = (apt) => ({
  ...featuresFromApartment(apt), season: "mid", nightlyPrice: apt.nightlyPrice ?? "",
});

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
  const requestId = useRef(0);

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
      setError({ message: "Complete the highlighted fields to update the estimate.", fields: clientErrors });
      return;
    }
    const id = ++requestId.current;
    setLoading(true);
    const timer = setTimeout(async () => {
      try {
        const data = await api.estimate(user.token, {
          ...featurePayload(features),
          season: features.season,
          nightlyPrice: features.nightlyPrice === "" ? null : Number(features.nightlyPrice),
        });
        if (id !== requestId.current) return; // a newer request is on its way
        setResult(data);
        setError(null);
      } catch (err) {
        if (id !== requestId.current) return;
        setError({ message: err.message, fields: err instanceof ApiError ? err.fieldErrors() : {} });
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    }, DEBOUNCE_MS);
    return () => clearTimeout(timer);
  }, [features, user.token]);

  const change = (key, value) => setFeatures((f) => ({ ...f, [key]: value }));
  const set = (key) => (value) => change(key, value);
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

  const fieldErr = error?.fields || {};
  const seasons = (options?.seasons || ["low", "mid", "high"]).map((s) => ({ value: s, label: capitalize(s) }));

  return (
    <section>
      <div className="section-head">
        <div>
          <h1>Price estimator</h1>
          <p className="muted">Describe the apartment and change any detail to see how the fair price reacts.</p>
        </div>
      </div>

      {apartment && (
        <div className="banner info">
          <span>Analysing <strong>{apartment.title}</strong>{changed && " — what-if changes are not saved"}</span>
          <span className="banner-actions">
            {changed && <button className="btn ghost small" onClick={() => setFeatures(fromApartment(apartment))}>Reset to saved</button>}
            <button className="btn ghost small" onClick={onClearApartment}>New estimate</button>
          </span>
        </div>
      )}

      <div className="estimator">
        <form className="estimator-form card" onSubmit={(e) => e.preventDefault()} noValidate>
          <FeatureFields idPrefix="e" values={features} onChange={change} errors={fieldErr} options={options} />
          <Field label="Season">
            <Segmented label="Season" options={seasons} value={features.season} onChange={set("season")} />
          </Field>
          <Field label="Your current price (optional)" htmlFor="e-price" error={fieldErr.nightlyPrice}
            hint="We will tell you whether it is fair.">
            <div className="input-prefix">
              <span>$</span>
              <input id="e-price" type="number" min="1" max="10000" value={features.nightlyPrice}
                onChange={(e) => set("nightlyPrice")(e.target.value)} placeholder="—" />
            </div>
          </Field>
        </form>

        <div className="estimator-result">
          {error && !result && <div className="card empty"><p>{error.message}</p></div>}
          {error && result && <div className="banner error">{error.message}</div>}
          {!result && !error && <div className="card result skeleton tall" aria-label="Loading estimate" />}
          {result && (
            <EstimateResult
              result={result}
              baseline={apartment ? baseline : null}
              loading={loading}
              onTryAmenity={tryAmenity}
              onApply={apartment && !changed ? applyPrice : null}
              applying={applying}
            />
          )}
        </div>
      </div>
    </section>
  );
}
