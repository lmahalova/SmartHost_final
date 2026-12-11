import { X } from "lucide-react";
import { useEffect, useRef } from "react";

const FOCUSABLE = 'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), ' +
  'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Accessible dialog: traps Tab focus inside, closes on Escape or a click on the backdrop,
 * and gives focus back to the element that opened it. Rendered as a <form> when onSubmit is given,
 * so the sticky footer's submit button works.
 */
export default function Modal({ title, titleId, onClose, onSubmit, footer, wide = false, initialFocus, children }) {
  const dialog = useRef(null);

  useEffect(() => {
    const opener = document.activeElement;
    const focusables = () => [...dialog.current.querySelectorAll(FOCUSABLE)];
    (initialFocus?.current || focusables()[0])?.focus();

    function onKey(e) {
      if (e.key === "Escape") {
        e.stopPropagation();
        onClose();
      } else if (e.key === "Tab") {
        const items = focusables();
        if (!items.length) return;
        const first = items[0], last = items[items.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    }
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("keydown", onKey);
      opener?.focus?.();
    };
    // Run once per opening; onClose may change identity between renders.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const Box = onSubmit ? "form" : "div";
  return (
    <div className="modal-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <Box ref={dialog} className={"modal" + (wide ? " wide" : "")} role="dialog" aria-modal="true"
        aria-labelledby={titleId} onSubmit={onSubmit} noValidate={onSubmit ? true : undefined}>
        <header className="modal-head">
          <h2 id={titleId}>{title}</h2>
          <button type="button" className="btn ghost icon-only small" onClick={onClose} aria-label="Close">
            <X className="icon" aria-hidden />
          </button>
        </header>
        <div className="modal-body">{children}</div>
        {footer && <footer className="modal-foot">{footer}</footer>}
      </Box>
    </div>
  );
}
