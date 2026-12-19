import { useState } from "react";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { Notice } from "./Shared.jsx";

export default function SignIn() {
  const { demoLogin, firebaseLogin, firebaseRegister, firebaseEnabled } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [registering, setRegistering] = useState(false);
  const [message, setMessage] = useState("");

  const run = async (action) => {
    setError("");
    setMessage("");
    setBusy(true);
    try {
      await action();
    } catch (reason) {
      setError(reason.response?.data?.error || reason.message || "Sign-in failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <main className="signin-screen">
      <div className="signin-copy">
        <div className="brand brand-light"><span className="brand-icon"><ShieldCheck size={20} /></span>ConsentTrace</div>
        <div className="signin-message">
          <div className="eyebrow">PRIVACY OPERATIONS, MADE VISIBLE</div>
          <h1>One request.<br />Every data location.<br /><span>Verified erasure.</span></h1>
          <p>Coordinate customer privacy requests across databases, logs, analytics, backups, and service providers—with evidence at every step.</p>
          <div className="signin-proof"><span className="proof-dot" /> Trace each operation from request to resolution</div>
          <div className="landing-highlights">
            <div><span>01</span><b>Map your data</b><small>See registered databases, caches, logs, analytics, backups, and provider workflows.</small></div>
            <div><span>02</span><b>Coordinate erasure</b><small>Run location-by-location operations, retries, and operator-confirmed actions.</small></div>
            <div><span>03</span><b>Keep evidence</b><small>Review a privacy-preserving audit trail and export sanitized operation reports.</small></div>
          </div>
        </div>
        <div className="signin-footer">ConsentTrace · Privacy operations workspace</div>
      </div>
      <section className="signin-panel">
        <div className="signin-card">
          <div className="brand brand-dark"><span className="brand-icon"><ShieldCheck size={20} /></span>ConsentTrace</div>
          <h2>Welcome back</h2>
          <p className="muted">Sign in to your privacy workspace.</p>
          <Notice>{error}</Notice>
          {message && <Notice tone="success">{message}</Notice>}
          {firebaseEnabled ? (
            <form className="stack-form" onSubmit={(event) => {
              event.preventDefault();
              if (registering) {
                run(async () => {
                  await firebaseRegister(email, password);
                  setRegistering(false);
                  setMessage("Account created. Verify your email, then sign in using the matching customer email address.");
                });
              } else {
                run(() => firebaseLogin(email, password));
              }
            }}>
              <label>Email address<input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} /></label>
              <label>Password<input type="password" autoComplete={registering ? "new-password" : "current-password"} minLength={8} required value={password} onChange={(event) => setPassword(event.target.value)} /></label>
              <button className="button button-primary button-wide" disabled={busy}>
                {busy ? "Please wait…" : registering ? "Create customer account" : "Sign in"} <ArrowRight size={16} />
              </button>
              <button type="button" className="text-button" onClick={() => { setRegistering(!registering); setError(""); setMessage(""); }}>
                {registering ? "Already registered? Sign in" : "Create a customer account"}
              </button>
            </form>
          ) : (
            <div className="demo-login">
              <div className="demo-label">LOCAL DEMONSTRATION</div>
              <p>Choose a workspace role to explore the end-to-end demo. Demo access is local-only.</p>
              <button className="button button-primary button-wide" disabled={busy} onClick={() => run(() => demoLogin("admin"))}>Continue as administrator <ArrowRight size={16} /></button>
              <button className="button button-secondary button-wide" disabled={busy} onClick={() => run(() => demoLogin("customer"))}>Open customer privacy portal <ArrowRight size={16} /></button>
              <button className="text-button" disabled={busy} onClick={() => run(() => demoLogin("auditor"))}>Continue as auditor</button>
            </div>
          )}
          <div className="signin-security"><ShieldCheck size={16} /> Personal data remains in your configured workspace.</div>
        </div>
      </section>
    </main>
  );
}
