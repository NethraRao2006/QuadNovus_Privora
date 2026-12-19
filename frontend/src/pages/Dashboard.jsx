import { useEffect, useState } from "react";
import { Activity, Archive, CheckCircle2, Database, Users, ArrowUpRight, RefreshCw } from "lucide-react";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { Link } from "react-router-dom";
import api from "../services/api.js";
import { EmptyState, Notice, PageHeader, StatusBadge } from "../components/Shared.jsx";
import StatCard from "../components/StatCard.jsx";

const colors = ["#228d75", "#e7a547", "#c65c63", "#a9b5c5"];

export default function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const load = () => api.get("/api/reports/overview").then(({ data: value }) => {
    setData(value);
    setError("");
  }).catch((reason) => setError(reason.response?.data?.error || "Could not load dashboard data."));
  useEffect(() => { load(); }, []);
  const chartData = Object.entries(data?.operation_statuses || {}).map(([name, value]) => ({ name: name.replaceAll("_", " "), value })).filter((item) => item.value > 0);

  return (
    <>
      <PageHeader eyebrow="PRIVACY OPERATIONS" title="Good morning, Raju" description="Here's the status of customer privacy across your workspace." action={<button className="button button-secondary" onClick={load}><RefreshCw size={15} /> Refresh</button>} />
      <Notice>{error}</Notice>
      <div className="stat-grid">
        <StatCard label="Total customers" value={data?.total_customers} note="Across active records" icon={Users} tone="blue" />
        <StatCard label="Active consents" value={data?.active_consents} note="Purpose-specific records" icon={CheckCircle2} tone="green" />
        <StatCard label="Open requests" value={data?.pending_requests} note="Require review or action" icon={Archive} tone="orange" />
        <StatCard label="Data locations" value={data?.registered_locations} note="Registered in inventory" icon={Database} tone="teal" />
      </div>
      <div className="dashboard-grid">
        <section className="panel recent-panel">
          <div className="panel-heading"><div><h2>Recent erasure requests</h2><p>Track progress across connected locations.</p></div><Link className="inline-link" to="/requests">View all <ArrowUpRight size={15} /></Link></div>
          {data?.recent_requests?.length ? (
            <div className="table-wrap"><table><thead><tr><th>Request</th><th>Type</th><th>Submitted</th><th>Status</th></tr></thead>
              <tbody>{data.recent_requests.map((item) => <tr key={item.id}>
                <td><Link className="request-id" to={`/requests/${item.id}`}>{item.id}</Link></td>
                <td className="capitalize">{item.request_type.replaceAll("_", " ")}</td>
                <td>{new Date(item.submitted_at).toLocaleDateString()}</td>
                <td><StatusBadge status={item.status} /></td>
              </tr>)}</tbody>
            </table></div>
          ) : <EmptyState title="No requests yet" detail="New customer requests will appear here." />}
        </section>
        <section className="panel chart-panel">
          <div className="panel-heading"><div><h2>Deletion operations</h2><p>Latest operation outcomes.</p></div><Activity size={18} className="muted-icon" /></div>
          {chartData.length ? <>
            <div className="chart-area"><ResponsiveContainer width="100%" height="100%"><PieChart>
              <Pie data={chartData} dataKey="value" nameKey="name" innerRadius={58} outerRadius={83} paddingAngle={4}>
                {chartData.map((entry, index) => <Cell key={entry.name} fill={colors[index % colors.length]} />)}
              </Pie>
              <Tooltip formatter={(value, name) => [value, name]} />
            </PieChart></ResponsiveContainer></div>
            <div className="chart-legend">{chartData.map((entry, index) => <div key={entry.name}><span style={{ background: colors[index % colors.length] }} />{entry.name}<b>{entry.value}</b></div>)}</div>
          </> : <EmptyState title="Nothing to chart" detail="Operation outcomes appear after a request is processed." />}
        </section>
      </div>
      <div className="callout-banner"><div className="callout-icon"><ShieldCheckIcon /></div><div><b>One request, every data location.</b><p>ConsentTrace keeps an operation-level record so no deletion is marked complete while required work remains unresolved.</p></div><Link to="/inventory" className="inline-link">Review inventory <ArrowUpRight size={15} /></Link></div>
    </>
  );
}

function ShieldCheckIcon() {
  return <Database size={19} />;
}
