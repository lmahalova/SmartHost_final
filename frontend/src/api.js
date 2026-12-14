// Thin client for the SmartHost REST API (see docs/API.md).
// Every response uses the envelope { success, message, data, meta } or
// { success: false, error: { code, message, details } }.

const BASE = "/api/v1";

// Demo accounts seeded by the backend (app/accounts.py). Password for all: demo1234
export const DEMO_ACCOUNTS = [
  { email: "host.a@smarthost.test", label: "Host A", role: "host" },
  { email: "host.b@smarthost.test", label: "Host B", role: "host" },
  { email: "guest@smarthost.test", label: "Demo Guest", role: "user" },
  { email: "admin@smarthost.test", label: "Administrator", role: "admin" },
];
export const DEMO_PASSWORD = "demo1234";

export const ROLE_LABELS = { host: "Host", user: "User", admin: "Admin" };

// Called when the server rejects the session token (e.g. after a backend restart).
let onUnauthorized = null;
export function setUnauthorizedHandler(handler) {
  onUnauthorized = handler;
}

export class ApiError extends Error {
  constructor(status, code, message, details = []) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }

  /** Field-level messages as { field: message } (from VALIDATION_ERROR details). */
  fieldErrors() {
    const out = {};
    for (const d of this.details || []) {
      if (d.field && !out[d.field]) out[d.field] = d.message;
    }
    return out;
  }
}

async function request(path, { method = "GET", body, token } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let res;
  try {
    res = await fetch(BASE + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Cannot reach the SmartHost API. Is the backend running?");
  }

  let json = null;
  try {
    json = await res.json();
  } catch {
    /* non-JSON response */
  }
  if (!res.ok || !json || json.success !== true) {
    const e = (json && json.error) || {};
    const error = new ApiError(res.status, e.code || "INTERNAL_ERROR",
      e.message || `Request failed with status ${res.status}.`, e.details || []);
    if (res.status === 401 && token && onUnauthorized) onUnauthorized(error);
    throw error;
  }
  return json;
}

function query(params) {
  const clean = Object.entries(params || {}).filter(([, v]) => v !== "" && v !== null && v !== undefined);
  return clean.length ? "?" + new URLSearchParams(clean).toString() : "";
}

export const api = {
  options: () => request("/options").then((r) => r.data),

  register: (data) => request("/auth/register", { method: "POST", body: data }).then((r) => r.data),

  login: (email, password) =>
    request("/auth/login", { method: "POST", body: { email, password } }).then((r) => r.data),

  me: (token) => request("/auth/me", { token }).then((r) => r.data),

  logout: (token) => request("/auth/logout", { method: "POST", token }),

  listApartments: (token, params) =>
    request("/apartments" + query({ perPage: 50, ...params }), { token }),

  createApartment: (token, data) =>
    request("/apartments", { method: "POST", body: data, token }).then((r) => r.data),

  updateApartment: (token, id, data) =>
    request(`/apartments/${encodeURIComponent(id)}`, { method: "PUT", body: data, token }).then((r) => r.data),

  deleteApartment: (token, id) =>
    request(`/apartments/${encodeURIComponent(id)}`, { method: "DELETE", token }),

  estimate: (token, features) =>
    request("/estimates", { method: "POST", body: features, token }).then((r) => r.data),

  saveEstimate: (token, features) =>
    request("/saved-estimates", { method: "POST", body: features, token }).then((r) => r.data),

  savedEstimates: (token) => request("/saved-estimates", { token }).then((r) => r.data),

  deleteSavedEstimate: (token, id) =>
    request(`/saved-estimates/${encodeURIComponent(id)}`, { method: "DELETE", token }),

  apartmentEstimate: (token, id, season) =>
    request(`/apartments/${encodeURIComponent(id)}/estimate` + query({ season }), { token }).then((r) => r.data),
};

/** The writable apartment fields, in the shape PUT/POST expect (features follow the dataset columns). */
export function apartmentPayload(apt) {
  return {
    title: apt.title,
    city: apt.city,
    propertyType: apt.propertyType,
    roomType: apt.roomType,
    accommodates: apt.accommodates,
    bedrooms: apt.bedrooms,
    beds: apt.beds,
    bathrooms: apt.bathrooms,
    amenities: apt.amenities || [],
    hostIsSuperhost: Boolean(apt.hostIsSuperhost),
    numberOfReviews: apt.numberOfReviews ?? 0,
    reviewScoresRating: apt.reviewScoresRating ?? null,
    latitude: apt.latitude ?? null,
    longitude: apt.longitude ?? null,
    description: apt.description || null,
    nightlyPrice: apt.nightlyPrice ?? null,
  };
}

export function formatPrice(value) {
  if (value === null || value === undefined) return "—";
  return "$" + Math.round(value).toLocaleString("en-US");
}
