import { useCallback, useEffect, useState } from "react";
import { api, setUnauthorizedHandler } from "./api.js";
import ApartmentList from "./components/ApartmentList.jsx";
import ApiDownBanner from "./components/ApiDownBanner.jsx";
import AuthPage from "./components/AuthPage.jsx";
import Estimator from "./components/Estimator.jsx";
import SiteFooter from "./components/SiteFooter.jsx";
import TopBar from "./components/TopBar.jsx";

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
      <a className="skip-link" href="#main">Skip to content</a>
      <TopBar user={user} view={view} onNavigate={setView} canManage={canManage} onLogout={logOut} />

      <main id="main" className="container">
        {apiDown && <ApiDownBanner />}
        {checking && !user ? (
          <div className="skeleton tall" aria-label="Loading" />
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

      <SiteFooter />

      {toast && (
        <div key={toast.id} className={"toast " + toast.kind} role="status">{toast.message}</div>
      )}
    </div>
  );
}
