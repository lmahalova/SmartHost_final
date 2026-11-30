import { useCallback, useEffect, useState } from "react";
import { ROLE_LABELS, api, setUnauthorizedHandler } from "./api.js";
import ApartmentList from "./components/ApartmentList.jsx";
import AuthPage from "./components/AuthPage.jsx";
import Estimator from "./components/Estimator.jsx";

const TOKEN_KEY = "smarthost.token";

export default function App() {
  // null = logged out; { id, name, email, role, token } = logged in
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(() => Boolean(localStorage.getItem(TOKEN_KEY)));
  const [authNotice, setAuthNotice] = useState("");
  const [view, setView] = useState("apartments");
  const [options, setOptions] = useState(null);
  const [apiDown, setApiDown] = useState(false);
  const [estimateFor, setEstimateFor] = useState(null); // apartment opened in the estimator
  const [toast, setToast] = useState(null);

  const endSession = useCallback((notice = "") => {
    localStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setEstimateFor(null);
    setView("apartments");
    setAuthNotice(notice);
  }, []);

  // Restore the session after a page reload.
  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) return;
    api.me(token)
      .then((me) => setUser({ ...me, token }))
      .catch(() => localStorage.removeItem(TOKEN_KEY))
      .finally(() => setChecking(false));
  }, []);

  // Sessions live in server memory, so a backend restart logs everyone out.
  useEffect(() => {
    setUnauthorizedHandler(() => endSession("Your session has ended. Please log in again."));
    return () => setUnauthorizedHandler(null);
  }, [endSession]);

  useEffect(() => {
    api.options().then(setOptions).catch(() => setApiDown(true));
  }, []);

  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), 3500);
    return () => clearTimeout(t);
  }, [toast]);

  const notify = useCallback((message, kind = "success") => setToast({ message, kind, id: Date.now() }), []);

  function loggedIn(account) {
    localStorage.setItem(TOKEN_KEY, account.token);
    setUser(account);
    setAuthNotice("");
    setView("apartments");
    notify(`Welcome, ${account.name}!`);
  }

  async function logOut() {
    try {
      await api.logout(user.token);
    } catch {
      /* the session may already be gone; log out locally anyway */
    }
    endSession();
  }

  function openEstimate(apt) {
    setEstimateFor(apt);
    setView("estimator");
  }

  const canManage = user && (user.role === "host" || user.role === "admin");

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
          {canManage && (
            <nav className="tabs" aria-label="Main">
              <button className={view === "apartments" ? "on" : ""} onClick={() => setView("apartments")}>
                {user.role === "admin" ? "Apartments" : "My apartments"}
              </button>
              <button className={view === "estimator" ? "on" : ""} onClick={() => setView("estimator")}>Price estimator</button>
            </nav>
          )}
          {user && (
            <div className="account">
              <span className="avatar" aria-hidden>{user.name.charAt(0).toUpperCase()}</span>
              <span className="account-name">
                <strong>{user.name}</strong>
                <span className={"role-badge " + user.role}>{ROLE_LABELS[user.role] || user.role}</span>
              </span>
              <button className="btn ghost small" onClick={logOut}>Log out</button>
            </div>
          )}
        </div>
      </header>

      <main className="container">
        {apiDown && (
          <div className="banner error">
            The SmartHost API is not reachable. Start the backend with
            <code>python -m uvicorn app.main:app --reload</code> and refresh this page.
          </div>
        )}
        {checking && !user ? (
          <div className="card result skeleton tall" aria-label="Loading" />
        ) : !user ? (
          <AuthPage onAuthenticated={loggedIn} notice={authNotice} />
        ) : view === "estimator" && canManage ? (
          <Estimator
            key={user.token}
            user={user}
            options={options}
            apartment={estimateFor}
            onClearApartment={() => setEstimateFor(null)}
            onApartmentSaved={setEstimateFor}
            notify={notify}
          />
        ) : (
          <ApartmentList key={user.token} user={user} options={options} onEstimate={openEstimate} notify={notify} />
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
