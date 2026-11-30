import { useState } from "react";
import { ApiError, DEMO_ACCOUNTS, DEMO_PASSWORD, ROLE_LABELS, api } from "../api.js";
import { Field } from "./fields.jsx";
import "../auth.css";

const ROLE_CHOICES = [
  {
    value: "host",
    title: "I'm a host",
    text: "List my properties, manage them and get fair price estimates.",
    icon: "🏠",
  },
  {
    value: "user",
    title: "I'm a user",
    text: "Browse properties and compare their prices with the estimated price.",
    icon: "🔍",
  },
];

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function validateRegister(f) {
  const e = {};
  if (f.name.trim().length < 2) e.name = "Name must contain at least 2 characters.";
  if (!EMAIL_RE.test(f.email.trim())) e.email = "Enter a valid email address.";
  if (f.password.length < 8) e.password = "Password must contain at least 8 characters.";
  else if (!/[a-zA-Z]/.test(f.password) || !/\d/.test(f.password))
    e.password = "Password must contain both letters and numbers.";
  if (f.confirm !== f.password) e.confirm = "Passwords do not match.";
  return e;
}

/** Login and registration screen shown when nobody is logged in. */
export default function AuthPage({ onAuthenticated, notice }) {
  const [mode, setMode] = useState("login"); // login | register
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "", role: "host" });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => {
    setForm((f) => ({ ...f, [key]: e.target.value }));
    setErrors((x) => ({ ...x, [key]: undefined }));
  };

  function switchMode(next) {
    setMode(next);
    setErrors({});
    setFormError("");
  }

  async function run(action) {
    setBusy(true);
    setFormError("");
    try {
      const { user, token } = await action();
      onAuthenticated({ ...user, token });
    } catch (err) {
      if (err instanceof ApiError && err.code === "VALIDATION_ERROR") setErrors(err.fieldErrors());
      else if (err instanceof ApiError && err.code === "CONFLICT") setErrors({ email: err.message });
      else setFormError(err.message);
    } finally {
      setBusy(false);
    }
  }

  function submit(e) {
    e.preventDefault();
    if (mode === "register") {
      const clientErrors = validateRegister(form);
      setErrors(clientErrors);
      if (Object.keys(clientErrors).length) return;
      run(() => api.register({ name: form.name.trim(), email: form.email.trim(), password: form.password, role: form.role }));
    } else {
      const clientErrors = {};
      if (!form.email.trim()) clientErrors.email = "Email is required.";
      if (!form.password) clientErrors.password = "Password is required.";
      setErrors(clientErrors);
      if (Object.keys(clientErrors).length) return;
      run(() => api.login(form.email.trim(), form.password));
    }
  }

  return (
    <div className="auth-page">
      <section className="auth-intro">
        <span className="logo big" aria-hidden>
          <svg viewBox="0 0 32 32"><path d="M8 17l8-7 8 7v8h-5v-5h-6v5H8z" fill="currentColor" /></svg>
        </span>
        <h1>Fair prices for every stay</h1>
        <p>
          SmartHost estimates a fair nightly price for Airbnb-style apartments from their details,
          and explains what drives it.
        </p>
        <ul className="auth-points">
          <li><strong>Hosts</strong> list and manage their properties and see their estimated price.</li>
          <li><strong>Users</strong> browse properties and compare each price with its estimate.</li>
        </ul>
      </section>

      <section className="auth-card card">
        <div className="auth-tabs" role="tablist">
          <button role="tab" aria-selected={mode === "login"} className={mode === "login" ? "on" : ""}
            onClick={() => switchMode("login")}>Log in</button>
          <button role="tab" aria-selected={mode === "register"} className={mode === "register" ? "on" : ""}
            onClick={() => switchMode("register")}>Create account</button>
        </div>

        {notice && <div className="banner info">{notice}</div>}
        {formError && <div className="banner error">{formError}</div>}

        <form onSubmit={submit} noValidate>
          {mode === "register" && (
            <>
              <fieldset className="role-choice">
                <legend>Account type</legend>
                {ROLE_CHOICES.map((r) => (
                  <label key={r.value} className={"role-option" + (form.role === r.value ? " on" : "")}>
                    <input type="radio" name="role" value={r.value} checked={form.role === r.value}
                      onChange={set("role")} />
                    <span className="role-icon" aria-hidden>{r.icon}</span>
                    <span>
                      <strong>{r.title}</strong>
                      <small>{r.text}</small>
                    </span>
                  </label>
                ))}
              </fieldset>
              {errors.role && <p className="field-error">{errors.role}</p>}

              <Field label="Full name" htmlFor="a-name" error={errors.name}>
                <input id="a-name" autoComplete="name" value={form.name} onChange={set("name")} />
              </Field>
            </>
          )}

          <Field label="Email" htmlFor="a-email" error={errors.email}>
            <input id="a-email" type="email" autoComplete="email" value={form.email} onChange={set("email")} />
          </Field>
          <Field label="Password" htmlFor="a-password" error={errors.password}
            hint={mode === "register" ? "At least 8 characters, with letters and numbers." : undefined}>
            <input id="a-password" type="password" value={form.password} onChange={set("password")}
              autoComplete={mode === "register" ? "new-password" : "current-password"} />
          </Field>
          {mode === "register" && (
            <Field label="Confirm password" htmlFor="a-confirm" error={errors.confirm}>
              <input id="a-confirm" type="password" autoComplete="new-password" value={form.confirm}
                onChange={set("confirm")} />
            </Field>
          )}

          <button type="submit" className="btn primary wide" disabled={busy}>
            {busy ? "Please wait…" : mode === "register" ? "Create account" : "Log in"}
          </button>
        </form>

        {mode === "login" ? (
          <>
            <p className="auth-switch muted">
              New to SmartHost? <button className="link" onClick={() => switchMode("register")}>Create an account</button>
            </p>
            <div className="demo-accounts">
              <p className="muted">Demo accounts (password <code>{DEMO_PASSWORD}</code>):</p>
              <div className="demo-list">
                {DEMO_ACCOUNTS.map((d) => (
                  <button key={d.email} className="btn ghost small" disabled={busy}
                    onClick={() => run(() => api.login(d.email, DEMO_PASSWORD))}>
                    {d.label} <span className="muted">· {ROLE_LABELS[d.role]}</span>
                  </button>
                ))}
              </div>
            </div>
          </>
        ) : (
          <p className="auth-switch muted">
            Already have an account? <button className="link" onClick={() => switchMode("login")}>Log in</button>
          </p>
        )}
      </section>
    </div>
  );
}
