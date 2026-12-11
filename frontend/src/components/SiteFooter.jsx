import { BrandMark } from "./TopBar.jsx";

/** Slim product footer; the course line stays, in small muted text. */
export default function SiteFooter() {
  return (
    <footer className="footer">
      <div className="footer-inner">
        <span className="brand"><BrandMark />SmartHost</span>
        <span>Fair nightly prices from real listings.</span>
        <span>CSCI 3509 Software Engineering · ADA University</span>
      </div>
    </footer>
  );
}
