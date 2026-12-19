import { useEffect, useState } from "react";
import { ArrowRight, Check, Clock3, ShieldCheck } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import api from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/Shared.jsx";

const labels = {
  order_processing: ["Order processing", "Use information to accept, fulfill, and support orders.", true],
  delivery_notifications: ["Delivery notifications", "Send essential updates about deliveries.", true],
  promotional_messages: ["Promotional messages", "Send offers and product announcements.", false],
  personalized_recommendations: ["Personalized recommendations", "Tailor product suggestions to your preferences.", false],
  analytics: ["Analytics", "Understand how customers use the store experience.", false],
};

export default function Consents({ portal = false }) {
  const { user } = useAuth();
  const navigate = useNavigate();
  const customerId = user.role === "customer" ? user.customer_id : "user_402";
  const [consents, setConsents] = useState([]);
  const [requests, setRequests] = useState([]);
  const [error, setError] = useState("");
  const [busyPurpose, setBusyPurpose] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const load = async () => {
    try {
      const [consentResult, requestResult] = await Promise.all([
        api.get(`/api/consents/${customerId}`),
        api.get("/api/erasure-requests"),
      ]);
      setConsents(consentResult.data.items);
      setRequests(requestResult.data.items);
      setError("");
    } catch (reason) {
      setError(reason.response?.data?.error || "Could not load privacy settings.");
    }
  };
  useEffect(() => { load(); }, [customerId]);

  const changeConsent = async (consent) => {
    if (labels[consent.purpose]?.[2]) return;
    setBusyPurpose(consent.purpose);
    try {
      if (consent.status === "active") {
        await api.patch(`/api/consents/${encodeURIComponent(consent.id)}/withdraw`);
      } else {
        await api.post("/api/consents", { customer_id: customerId, purpose: consent.purpose, status: "active" });
      }
      await load();
    } catch (reason) {
      setError(reason.response?.data?.error || "Could not update this permission.");
    } finally { setBusyPurpose(""); }
  };
  const submitErasure = async () => {
    if (!window.confirm("Submit an erasure request? The administrator will review and process deletion across registered locations.")) return;
    setSubmitting(true);
    try {
      const { data } = await api.post("/api/erasure-requests", { request_type: "erasure" });
      await load();
      navigate(`/requests/${data.id}`);
    } catch (reason) {
      setError(reason.response?.data?.error || "Could not submit the erasure request.");
    } finally { setSubmitting(false); }
  };
  const byPurpose = Object.fromEntries(consents.map((item) => [item.purpose, item]));

  return (
    <>
      <PageHeader eyebrow={portal ? "YOUR PRIVACY" : "CUSTOMER PRIVACY"} title={portal ? "Your privacy" : "Consent records"} description={portal ? "Manage optional permissions and track your privacy requests." : "Review purpose-specific permissions and their recorded history."} action={portal ? null : <span className="customer-ref">Customer · Ananya Kulkarni</span>} />
      <Notice>{error}</Notice>
      {portal && <div className="portal-welcome"><div className="portal-avatar">A</div><div><b>Ananya Kulkarni</b><span>Customer privacy portal · Account reference user_402</span></div><div className="portal-secure"><ShieldCheck size={16} /> Your account</div></div>}
      <div className="consent-layout">
        <section className="panel consent-panel">
          <div className="panel-heading"><div><h2>Permission by purpose</h2><p>Optional permissions can be changed individually at any time.</p></div><span className="history-tag"><Clock3 size={14} /> History retained</span></div>
          {CONSENT_LIST.map((purpose) => {
            const consent = byPurpose[purpose];
            const [title, description, required] = labels[purpose];
            const active = consent?.status === "active";
            return <article className="consent-row" key={purpose}>
              <div className="consent-icon"><ShieldCheck size={17} /></div>
              <div className="consent-info"><div className="consent-title">{title} {required && <span className="required-tag">Required</span>}</div><p>{description}</p>
                {consent?.history?.length > 0 && <div className="consent-history">Last updated {new Date(consent.updated_at).toLocaleString()} · {consent.history.length} event{consent.history.length === 1 ? "" : "s"}</div>}
              </div>
              <div className="consent-state"><StatusBadge status={active ? "active" : "withdrawn"} /><button className={`toggle ${active ? "on" : ""} ${required ? "locked" : ""}`} disabled={required || !consent?.customer_id || busyPurpose === purpose} aria-label={`${active ? "Withdraw" : "Grant"} ${title}`} onClick={() => consent && changeConsent(consent)}><span /></button></div>
            </article>;
          })}
          <div className="consent-note"><ShieldCheck size={16} /><span>Essential order and delivery processing is kept separate from optional marketing and analytics permissions.</span></div>
        </section>
        <aside className="panel erase-panel"><div className="erase-icon"><ShieldCheck size={20} /></div><div className="eyebrow">YOUR CHOICES</div><h2>Request data erasure</h2><p>Submit a request to review and remove your personal data from registered locations. You can follow each step as it progresses.</p>
          <button className="button button-danger button-wide" onClick={submitErasure} disabled={submitting}>{submitting ? "Submitting…" : "Request erasure"} <ArrowRight size={16} /></button>
          <div className="erase-explainer"><b>What happens next?</b><span>1. Your request is recorded</span><span>2. Each data location is checked</span><span>3. Progress and evidence are available</span></div>
        </aside>
      </div>
      <section className="panel portal-requests"><div className="panel-heading"><div><h2>Request history</h2><p>Follow requests linked to your privacy account.</p></div><Link to="/requests" className="inline-link">View requests <ArrowRight size={15} /></Link></div>
        {requests.length ? <div className="table-wrap"><table><thead><tr><th>Request ID</th><th>Submitted</th><th>Status</th><th></th></tr></thead><tbody>{requests.map((item) => <tr key={item.id}><td><Link className="request-id" to={`/requests/${item.id}`}>{item.id}</Link></td><td>{new Date(item.submitted_at).toLocaleString()}</td><td><StatusBadge status={item.status} /></td><td><Link className="inline-link" to={`/requests/${item.id}`}>Details <ArrowRight size={14} /></Link></td></tr>)}</tbody></table></div> : <EmptyState title="No privacy requests yet" detail="Your submitted requests will be listed here." />}
      </section>
    </>
  );
}

const CONSENT_LIST = Object.keys(labels);
