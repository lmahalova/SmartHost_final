import { ChevronDown, Home, LogOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ROLE_LABELS } from "../api.js";

export function BrandMark() {
  return <span className="brand-mark" aria-hidden><Home className="icon" /></span>;
}

/** Account button with a small menu (name, email, log out). Closes on Escape or an outside click. */
function AccountMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const trigger = useRef(null);

  useEffect(() => {
    if (!open) return;
    const onDown = (e) => !box.current?.contains(e.target) && setOpen(false);
    const onKey = (e) => { if (e.key === "Escape") { setOpen(false); trigger.current?.focus(); } };
    document.addEventListener("mousedown", onDown);
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("mousedown", onDown); document.removeEventListener("keydown", onKey); };
  }, [open]);

  const role = ROLE_LABELS[user.role] || user.role;
  return (
    <div className="account-menu" ref={box}>
      <button ref={trigger} type="button" className="account-trigger" aria-haspopup="menu" aria-expanded={open}
        onClick={() => setOpen((o) => !o)}>
        <span className="avatar" aria-hidden>{user.name.charAt(0).toUpperCase()}</span>
        <span className="account-text"><strong>{user.name}</strong><span>{role}</span></span>
        <ChevronDown className="icon" aria-hidden />
        <span className="sr-only">Account menu for {user.name}, {role}</span>
      </button>
      {open && (
        <div className="account-popover" role="menu">
          <p>{user.email}</p>
          <button type="button" role="menuitem" className="menu-item" autoFocus onClick={onLogout}>
            <LogOut className="icon" aria-hidden /> Log out
          </button>
        </div>
      )}
    </div>
  );
}

/** Sticky top bar: brand, the two views as text links, and the account menu. */
export default function TopBar({ user, view, onNavigate, canManage, onLogout }) {
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <a className="brand" href="#" onClick={(e) => { e.preventDefault(); onNavigate("apartments"); }}>
          <BrandMark /><span className="brand-name">SmartHost</span>
        </a>
        {canManage && (
          <nav className="nav-links" aria-label="Main">
            <button type="button" aria-current={view === "apartments" ? "page" : undefined} onClick={() => onNavigate("apartments")}>
              {user.role === "admin" ? "Apartments" : "My apartments"}
            </button>
            <button type="button" aria-current={view === "estimator" ? "page" : undefined} onClick={() => onNavigate("estimator")}>
              Price estimator
            </button>
          </nav>
        )}
        {user && <AccountMenu user={user} onLogout={onLogout} />}
      </div>
    </header>
  );
}
