import { ArrowDownRight, ArrowUpRight } from "lucide-react";

export default function StatCard({ label, value, note, icon: Icon, tone = "blue", change }) {
  return (
    <div className="stat-card">
      <div className={`stat-icon icon-${tone}`}><Icon size={19} /></div>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value ?? "—"}</div>
      <div className="stat-note">{change && (change > 0 ? <ArrowUpRight size={14} /> : <ArrowDownRight size={14} />)}{note}</div>
    </div>
  );
}
