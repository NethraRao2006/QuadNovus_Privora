import { useEffect, useState } from "react";
import { Download, FileCheck2, ShieldCheck } from "lucide-react";
import api from "../services/api.js";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/Shared.jsx";

export default function Audit() {
  const [events, setEvents] = useState([]);
  const [error, setError] = useState("");
  useEffect(() => {
    api.get("/api/audit-events").then(({ data }) => setEvents(data.items)).catch((reason) => setError(reason.response?.data?.error || "Could not load audit events."));
  }, []);
  const exportCsv = async () => {
    try {
      const response = await api.get("/api/reports/erasure", { responseType: "blob" });
      const url = URL.createObjectURL(response.data);
      const link = document.createElement("a");
      link.href = url;
      link.download = "consenttrace-erasure-evidence.csv";
      link.click();
      URL.revokeObjectURL(url);
    } catch (reason) {
      setError(reason.response?.data?.error || "Could not generate the evidence report.");
    }
  };
  return <>
    <PageHeader eyebrow="COMPLIANCE EVIDENCE" title="Audit evidence" description="Review the append-only history of privacy actions and export a sanitized operation report." action={<button className="button button-secondary" onClick={exportCsv}><Download size={15} /> Export CSV</button>} />
    <Notice>{error}</Notice>
    <div className="audit-assurance"><div className="assurance-icon"><ShieldCheck size={20} /></div><div><b>Privacy-preserving evidence</b><p>Audit events record actions, outcomes, locations and timestamps. Customer names, email addresses and phone numbers are excluded.</p></div><span><FileCheck2 size={15} /> Append-only</span></div>
    <section className="panel audit-panel"><div className="panel-heading"><div><h2>Activity history</h2><p>{events.length} recent event{events.length === 1 ? "" : "s"}</p></div></div>
      {events.length ? <div className="table-wrap"><table><thead><tr><th>Action</th><th>Request</th><th>Location</th><th>Result</th><th>Actor</th><th>Timestamp</th></tr></thead><tbody>
        {events.map((event) => <tr key={event.id}><td><b className="action-name">{event.action.replaceAll("_", " ")}</b></td><td><span className="request-id">{event.request_id || "—"}</span></td><td>{event.data_location_id?.replaceAll("_", " ") || "—"}</td><td><StatusBadge status={event.result} /></td><td className="capitalize">{event.actor_role}</td><td>{new Date(event.timestamp).toLocaleString()}</td></tr>)}
      </tbody></table></div> : <EmptyState title="No audit events yet" detail="Consent changes and erasure operations will be recorded here." />}
    </section>
  </>;
}
