import { useEffect, useState } from "react";
import { ArrowRight, Plus, Search } from "lucide-react";
import { Link } from "react-router-dom";
import api from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/Shared.jsx";

export default function Requests() {
  const { user } = useAuth();
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [customerId, setCustomerId] = useState("user_402");
  const load = () => api.get("/api/erasure-requests").then(({ data }) => setItems(data.items)).catch((reason) => setError(reason.response?.data?.error || "Could not load requests."));
  useEffect(() => { load(); }, []);

  const createRequest = async () => {
    setBusy(true);
    setError("");
    try {
      const payload = user.role === "customer" ? {} : { customer_id: customerId.trim() };
      const { data } = await api.post("/api/erasure-requests", { ...payload, request_type: "erasure" });
      await load();
      window.location.assign(`/requests/${data.id}`);
    } catch (reason) { setError(reason.response?.data?.error || "Could not create the request."); }
    finally { setBusy(false); }
  };
  const filtered = items.filter((item) => `${item.id} ${item.status} ${item.request_type}`.toLowerCase().includes(filter.toLowerCase()));
  return (
    <>
      <PageHeader eyebrow="REQUEST MANAGEMENT" title="Erasure requests" description="Coordinate customer requests and verify every operation across your data locations." action={<button className="button button-primary" onClick={createRequest} disabled={busy}><Plus size={16} /> {busy ? "Creating…" : "New request"}</button>} />
      <Notice>{error}</Notice>
      {user.role === "admin" && <div className="request-controls"><label>Customer reference<input value={customerId} onChange={(event) => setCustomerId(event.target.value)} aria-label="Customer reference" /></label><span>Demo seed customer: Ananya Kulkarni (user_402)</span></div>}
      <section className="panel request-list-panel">
        <div className="list-toolbar"><div><h2>All requests <span className="count-pill">{filtered.length}</span></h2><p>Submitted, processing, and resolved privacy requests.</p></div><label className="search-field"><Search size={16} /><input placeholder="Search request or status" value={filter} onChange={(event) => setFilter(event.target.value)} /></label></div>
        {filtered.length ? <div className="table-wrap"><table><thead><tr><th>Request ID</th><th>Request type</th><th>Submitted</th><th>Progress</th><th>Status</th><th></th></tr></thead>
          <tbody>{filtered.map((item) => <tr key={item.id}>
            <td><Link className="request-id" to={`/requests/${item.id}`}>{item.id}</Link></td><td className="capitalize">{item.request_type.replaceAll("_", " ")}</td><td>{new Date(item.submitted_at).toLocaleString()}</td><td>{item.status === "submitted" ? "Not started" : item.status === "completed" ? "All locations" : "In progress"}</td><td><StatusBadge status={item.status} /></td><td><Link to={`/requests/${item.id}`} className="row-arrow" aria-label="Open request"><ArrowRight size={16} /></Link></td>
          </tr>)}</tbody></table></div> : <EmptyState title="No matching requests" detail={items.length ? "Try another search." : "Create or submit a request to begin the workflow."} />}
      </section>
    </>
  );
}
