import { useCallback, useEffect, useState } from "react";
import { USERS, api } from "./api.js";
import ApartmentList from "./components/ApartmentList.jsx";
import Estimator from "./components/Estimator.jsx";

const TOKEN_KEY = "smarthost.token";

export default function App() {
  const [user, setUser] = useState(
    () => USERS.find((u) => u.token === localStorage.getItem(TOKEN_KEY)) || USERS[0]
  );
  const [view, setView] = useState("apartments");
  const [options, setOptions] = useState(null);
  const [apiDown, setApiDown] = useState(false);
  const [estimateFor, setEstimateFor] = useState(null); // apartment opened in the estimator
  const [toast, setToast] = useState(null);

  useEffect(() => {
    api.options().then(setOptions).catch(() => setApiDown(true));
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(t);
  }, [toast]);

  const notify = useCallback((message, kind = "success") => setToast({ message, kind, id: Date.now() }), []);

  function switchUser(token) {
    const next = USERS.find((u) => u.token === token);
    localStorage.setItem(TOKEN_KEY, next.token);
    setUser(next);
    setEstimateFor(null); // the previous user's apartment may not be visible to the new one
  }

  function openEstimate(apt) {
    setEstimateFor(apt);
    setView("estimator");
  }

  return (
    <div className="app">
      <header className="topbar">
        <div className="topbar-inner">
          <a className="brand" href="#" onClick={(e) => { e.preventDefault(); setView("apartments"); }}>
            <span className="logo" aria-hidden>
              <svg viewBox="0 0 32 32"><path d="M8 17l8-7 8 7v8h-5v-5h-6v5H8z" fill="currentColor" /></svg>
            </span>
            SmartHost
          </a>
          <nav className="tabs" aria-label="Main">
            <button className={view === "apartments" ? "on" : ""} onClick={() => setView("apartments")}>Apartments</button>
            <button className={view === "estimator" ? "on" : ""} onClick={() => setView("estimator")}>Price estimator</button>
          </nav>
          <label className="user-switch">
            <span className="avatar" aria-hidden>{user.name.charAt(0)}</span>
            <select value={user.token} onChange={(e) => switchUser(e.target.value)} aria-label="Signed in as">
              {USERS.map((u) => (
                <option key={u.token} value={u.token}>{u.name} ({u.role})</option>
              ))}
            </select>
          </label>
        </div>
      </header>

      <main className="container">
        {apiDown && (
          <div className="banner error">
            The SmartHost API is not reachable. Start the backend with
            <code>python -m uvicorn app.main:app --reload</code> and refresh this page.
          </div>
        )}
        {view === "apartments" ? (
          <ApartmentList key={user.token} user={user} options={options} onEstimate={openEstimate} notify={notify} />
        ) : (
          <Estimator
            key={user.token}
            user={user}
            options={options}
            apartment={estimateFor}
            onClearApartment={() => setEstimateFor(null)}
            onApartmentSaved={setEstimateFor}
            notify={notify}
          />
        )}
      </main>

      <footer className="footer">
        SmartHost · CSCI 3509 Software Engineering · Demo data resets when the server restarts
      </footer>

      {toast && (
        <div key={toast.id} className={"toast " + toast.kind} role="status">{toast.message}</div>
      )}
    </div>
  );
}
