import { useEffect, useState } from "react";
import { CircleHelp, Database, Edit3, Plus, Server, ShieldCheck, Trash2 } from "lucide-react";
import api from "../services/api.js";
import { EmptyState, Notice, PageHeader } from "../components/Shared.jsx";

const typeNames = {
  database: "Main database",
  cache: "Cache",
  logs: "Application logs",
  analytics: "Analytics events",
  backup: "Backups & exports",
  third_party: "Third-party service",
};

export default function Inventory() {
  const [locations, setLocations] = useState([]);
  const [selected, setSelected] = useState(null);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/api/data-locations").then(({ data }) => setLocations(data.items)).catch((reason) => setError(reason.response?.data?.error || "Could not load data locations."));
  useEffect(() => { load(); }, []);

  const save = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      if (editing.id) await api.put(`/api/data-locations/${editing.id}`, editing);
      else await api.post("/api/data-locations", editing);
      setEditing(null);
      await load();
    } catch (reason) {
      setError(reason.response?.data?.error || "Could not save this location.");
    } finally { setBusy(false); }
  };
  const remove = async (item) => {
    if (!window.confirm(`Remove ${item.name} from this inventory?`)) return;
    try {
      await api.delete(`/api/data-locations/${item.id}`);
      setSelected(null);
      await load();
    } catch (reason) { setError(reason.response?.data?.error || "Could not remove this location."); }
  };

  return (
    <>
      <PageHeader eyebrow="DATA GOVERNANCE" title="Data inventory" description="Know where customer data lives and how each location handles erasure." action={<button className="button button-primary" onClick={() => setEditing({ name: "", description: "", type: "third_party", categories: [] })}><Plus size={16} /> Add location</button>} />
      <Notice>{error}</Notice>
      <div className="inventory-summary"><div className="summary-icon"><Database size={19} /></div><div><b>{locations.length} registered locations</b><span>Inventory records describe this demo workspace's configured sources.</span></div><span className="summary-status"><span /> Synced</span></div>
      {locations.length ? <div className="inventory-grid">{locations.map((item) => (
        <article className="inventory-card" key={item.id}>
          <div className="inventory-card-top"><div className={`location-icon location-${item.type}`}><Server size={19} /></div><span className={`connection ${item.connection_status === "connected" ? "connected" : "manual"}`}><i />{item.connection_status === "connected" ? "Connected" : "Manual"}</span></div>
          <div className="location-type">{typeNames[item.type] || item.type}</div>
          <h2>{item.name}</h2><p className="location-description">{item.description}</p>
          <div className="location-categories">{(item.categories || []).map((category) => <span key={category}>{category}</span>)}</div>
          <div className="location-metrics"><div><small>RECORDS</small><b>{Number(item.record_count || 0).toLocaleString()}</b></div><div><small>ERASURE</small><b>{item.capability === "manual" ? "Manual action" : item.capability === "sanitization" ? "Sanitization" : "Automated"}</b></div></div>
          <div className="location-sync">Last synchronization · {item.last_synchronized ? new Date(item.last_synchronized).toLocaleString() : "On-demand local source"}</div>
          <div className="inventory-card-actions"><button className="text-button" onClick={() => setSelected(item)}><CircleHelp size={15} /> Inspect</button><button className="icon-button subtle" onClick={() => setEditing({ ...item })} aria-label={`Edit ${item.name}`}><Edit3 size={15} /></button>{item.id.startsWith("custom_") && <button className="icon-button subtle danger" onClick={() => remove(item)} aria-label={`Remove ${item.name}`}><Trash2 size={15} /></button>}</div>
        </article>
      ))}</div> : <EmptyState title="No data locations" detail="Register where customer information is stored." />}

      {selected && <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && setSelected(null)}><section className="modal-card">
        <button className="modal-close" onClick={() => setSelected(null)}>×</button><div className="modal-eyebrow">LOCATION DETAILS</div><h2>{selected.name}</h2><p>{selected.description}</p>
        <div className="detail-list"><div><span>Connection status</span><b>{selected.connection_status}</b></div><div><span>Deletion capability</span><b>{selected.capability}</b></div><div><span>Record count</span><b>{selected.record_count}</b></div><div><span>Integration</span><b>{selected.simulated ? "Demonstration adapter" : "Seed app data source"}</b></div></div>
        {selected.simulated && <Notice tone="warning">This location is a demonstration/manual workflow and is not connected to a live provider.</Notice>}
      </section></div>}
      {editing && <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && setEditing(null)}><form className="modal-card stack-form" onSubmit={save}>
        <button type="button" className="modal-close" onClick={() => setEditing(null)}>×</button><div className="modal-eyebrow">INVENTORY SETTINGS</div><h2>{editing.id ? "Edit location" : "Register a location"}</h2>
        <Notice>{error}</Notice>
        <label>Location name<input required maxLength={100} value={editing.name} onChange={(event) => setEditing({ ...editing, name: event.target.value })} /></label>
        <label>Description<textarea maxLength={500} rows={3} value={editing.description || ""} onChange={(event) => setEditing({ ...editing, description: event.target.value })} /></label>
        <label>Data categories<input placeholder="identity, contact, orders" value={(editing.categories || []).join(", ")} onChange={(event) => setEditing({ ...editing, categories: event.target.value.split(",").map((part) => part.trim()).filter(Boolean) })} /></label>
        <p className="form-helper"><ShieldCheck size={14} /> New connections default to a manual demo adapter until configured.</p>
        <button className="button button-primary button-wide" disabled={busy}>{busy ? "Saving…" : "Save location"}</button>
      </form></div>}
    </>
  );
}
