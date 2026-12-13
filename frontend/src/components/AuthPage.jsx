import { ArrowRight } from "lucide-react";
import { useRef, useState } from "react";
import "../auth.css";
import AuthForm from "./AuthForm.jsx";
import { HowItWorks, SampleEstimate } from "./LandingSections.jsx";

/** Logged-out landing page: hero, how it works, and the log in / create account card. */
export default function AuthPage({ onAuthenticated, notice }) {
  const [mode, setMode] = useState("login"); // login | register
  const authRef = useRef(null);

  function start() {
    setMode("register");
    authRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    // Move keyboard focus to the first field once the form has switched.
    setTimeout(() => authRef.current?.querySelector("input")?.focus(), 250);
  }

  return (
    <div className="landing">
      <section className="hero">
        <div className="hero-text">
          <p className="eyebrow">For Airbnb-style hosts</p>
          <h1>Fair prices for every stay</h1>
          <p className="hero-sub">
            Describe your apartment and get a nightly price estimated from real listings, with the reasons behind it.
          </p>
          <button type="button" className="btn primary large" onClick={start}>
            Get your fair price <ArrowRight className="icon" aria-hidden />
          </button>
        </div>
        <SampleEstimate />
      </section>

      <HowItWorks />

      <div ref={authRef} className="auth-anchor">
        <AuthForm mode={mode} onModeChange={setMode} onAuthenticated={onAuthenticated} notice={notice} />
      </div>
    </div>
  );
}
