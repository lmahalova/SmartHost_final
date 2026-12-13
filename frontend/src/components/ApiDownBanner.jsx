import { RefreshCw, ServerCrash } from "lucide-react";

/** Shown when the API cannot be reached: a friendly message, with the developer command folded away. */
export default function ApiDownBanner() {
  return (
    <div className="banner error" role="alert">
      <ServerCrash className="icon" aria-hidden />
      <span className="grow">SmartHost can't reach its server right now. Please try again in a moment.</span>
      <button type="button" className="btn small" onClick={() => window.location.reload()}>
        <RefreshCw className="icon" aria-hidden /> Try again
      </button>
      <details>
        <summary>For developers</summary>
        Start the backend with <code>python -m uvicorn app.main:app --reload</code> and refresh this page.
      </details>
    </div>
  );
}
