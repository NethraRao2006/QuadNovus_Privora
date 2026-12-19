import { useCallback, useEffect, useState } from "react";
import { ArrowLeft, CheckCircle2, Play, RotateCw, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import api from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/Shared.jsx";

const locationNames = {
  main_database: "Main database",
  cache: "Session cache",
  application_logs: "Application logs",
  analytics: "Analytics events",
  backups_exports: "Backups & exports",
  third_party: "Third-party services",
};

export default function RequestDetails() {
  const { requestId } = useParams();
  const { user } = useAuth();
  const [record, setRecord] = useState(null);
  const [operations, setOperations] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const canProcess = user.role === "admin";
  const load = useCallback(async () => {
    try {
      const [requestResult, operationResult] = await Promise.all([
        api.get(`/api/erasure-requests/${requestId}`),
        api.get(`/api/erasure-requests/${requestId}/operations`),
      ]);
      setRecord(requestResult.data);
      setOperations(operationResult.data.items);
      setError("");
    } catch (reason) { setError(reason.response?.data?.error || "Could not load request details."); }
  }, [requestId]);
  useEffect(() => { load(); }, [load]);

  const execute = async (retry = false) => {
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/erasure-requests/${requestId}/${retry ? "retry" : "process"}`);
      await load();
    } catch (reason) { setError(reason.response?.data?.error || "Could not process this request."); }
    finally { setBusy(false); }
  };
  const resolve = async (operationId) => {
    if (!note.trim()) return setError("Enter a short resolution note before confirming manual deletion.");
    setBusy(true);
    try {
      await api.post(`/api/deletion-operations/${operationId}/resolve`, { note: note.trim() });
      setNote("");
      await load();
    } catch (reason) { setError(reason.response?.data?.error || "Could not resolve this operation."); }
    finally { setBusy(false); }
  };

  if (!record && !error) return <div className="loading-state">Loading request…</div>;
  return <>
    <Link to="/requests" className="back-link"><ArrowLeft size={15} /> All requests</Link>
    <PageHeader eyebrow="REQUEST DETAILS" title={record?.id || "Request"} description={record ? `Submitted ${new Date(record.submitted_at).toLocaleString()}` : ""} action={canProcess && record?.status !== "completed" ? <button className="button button-primary" disabled={busy} onClick={() => execute(operations.some((item) => item.status === "failed"))}>{busy ? "Working…" : operations.length ? <><RotateCw size={15} /> Retry unresolved</> : <><Play size={15} /> Process request</>}</button> : null} />
    <Notice>{error}</Notice>
    {record && <div className="request-summary">
      <div><small>REQUEST TYPE</small><b className="capitalize">{record.request_type.replaceAll("_", " ")}</b></div><div><small>CURRENT STATUS</small><StatusBadge status={record.status} /></div><div><small>DATA LOCATIONS</small><b>{operations.length || 6} applicable</b></div><div><small>COMPLETED</small><b>{record.completion_info ? new Date(record.completion_info.completed_at).toLocaleString() : "—"}</b></div>
    </div>}
    <section className="panel operations-panel"><div className="panel-heading"><div><h2>Deletion operations</h2><p>Each location has its own outcome; unresolved actions keep the request open.</p></div><ShieldCheck size={19} className="muted-icon" /></div>
      {operations.length ? <div className="operation-list">{operations.map((operation) => <div className="operation-row" key={operation.id}>
        <div className={`operation-mark mark-${operation.status}`}>{operation.status === "completed" ? <CheckCircle2 size={18} /> : <ShieldCheck size={17} />}</div>
        <div className="operation-main"><b>{locationNames[operation.data_location_id] || operation.data_location_name || operation.data_location_id}</b><span>{operation.records_affected || 0} records affected · {operation.attempts} attempt{operation.attempts === 1 ? "" : "s"}</span>{operation.resolution_reference && <small className="resolution-note">Confirmation recorded · ref {operation.resolution_reference}</small>}</div>
        <StatusBadge status={operation.status} />
        {canProcess && operation.status === "manual_action_required" && <div className="resolve-inline"><input placeholder="Provider ticket reference (no personal data)" value={note} onChange={(event) => setNote(event.target.value)} maxLength={80} /><button className="button button-secondary button-small" disabled={busy} onClick={() => resolve(operation.id)}>Confirm resolved</button></div>}
      </div>)}</div> : <EmptyState title="Processing has not started" detail="Run the orchestrator to create one deletion operation per registered location." />}
    </section>
    <div className="request-integrity"><ShieldCheck size={17} /><span><b>Evidence integrity</b> — Audit events contain operation IDs, locations, results and timestamps, not customer contact details.</span></div>
  </>;
}
