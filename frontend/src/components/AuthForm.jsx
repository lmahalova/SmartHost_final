import { Home, Search } from "lucide-react";
import { useState } from "react";
import { ApiError, DEMO_ACCOUNTS, DEMO_PASSWORD, ROLE_LABELS, api } from "../api.js";
import { Field } from "./fields.jsx";

const ROLE_CHOICES = [
  { value: "host", title: "I'm a host", text: "List my places and get fair price estimates.", Icon: Home },
  { value: "user", title: "I'm a guest", text: "Browse places and compare each price with its estimate.", Icon: Search },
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

/** Log in / create account card, with a quiet row of demo accounts. */
export default function AuthForm({ mode, onModeChange, onAuthenticated, notice }) {
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "", role: "host" });
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (key) => (e) => {
    setForm((f) => ({ ...f, [key]: e.target.value }));
    setErrors((x) => ({ ...x, [key]: undefined }));
  };

  function switchMode(next) {
    onModeChange(next);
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

  const register = mode === "register";
  return (
    <section className="auth-card card" aria-labelledby="auth-title">
      <h2 id="auth-title">{register ? "Create your account" : "Welcome back"}</h2>
      <p className="muted auth-sub">
        {register ? "Already have an account? " : "New to SmartHost? "}
        <button type="button" className="link" onClick={() => switchMode(register ? "login" : "register")}>
          {register ? "Log in" : "Create an account"}
        </button>
      </p>

      {notice && <div className="banner" role="status">{notice}</div>}
      {formError && <div className="banner error" role="alert">{formError}</div>}

      <form onSubmit={submit} noValidate>
        {register && (
          <>
            <fieldset className="role-choice">
              <legend className="sr-only">Account type</legend>
              {ROLE_CHOICES.map(({ value, title, text, Icon }) => (
                <label key={value} className={"role-option" + (form.role === value ? " on" : "")}>
                  <input type="radio" name="role" value={value} checked={form.role === value} onChange={set("role")} />
                  <Icon className="icon" aria-hidden />
                  <span><strong>{title}</strong><small>{text}</small></span>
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
          hint={register ? "At least 8 characters, with letters and numbers." : undefined}>
          <input id="a-password" type="password" value={form.password} onChange={set("password")}
            autoComplete={register ? "new-password" : "current-password"} />
        </Field>
        {register && (
          <Field label="Confirm password" htmlFor="a-confirm" error={errors.confirm}>
            <input id="a-confirm" type="password" autoComplete="new-password" value={form.confirm} onChange={set("confirm")} />
          </Field>
        )}

        <button type="submit" className="btn primary wide large" disabled={busy}>
          {busy ? "Please wait…" : register ? "Create account" : "Log in"}
        </button>
      </form>

      {!register && (
        <div className="demo-row">
          <p>Try a demo account <span className="muted">(password <code>{DEMO_PASSWORD}</code>)</span></p>
          <div className="demo-list">
            {DEMO_ACCOUNTS.map((d) => (
              <button key={d.email} type="button" className="btn ghost small" disabled={busy}
                onClick={() => run(() => api.login(d.email, DEMO_PASSWORD))}>
                {d.label} <span className="muted">· {ROLE_LABELS[d.role]}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </section>
  );
}
