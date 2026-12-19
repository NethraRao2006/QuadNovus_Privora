import { AlertCircle, CheckCircle2, Clock3, LoaderCircle, XCircle } from "lucide-react";

const statusNames = {
  submitted: "Submitted",
  identity_verification_pending: "Verification pending",
  under_review: "Under review",
  processing: "Processing",
  partially_completed: "Partially completed",
  manual_action_required: "Manual action",
  completed: "Completed",
  rejected: "Rejected",
  failed: "Failed",
  pending: "Pending",
  active: "Active",
  withdrawn: "Withdrawn",
};

const statusIcons = {
  completed: CheckCircle2,
  failed: XCircle,
  rejected: XCircle,
  manual_action_required: AlertCircle,
  partially_completed: AlertCircle,
  submitted: Clock3,
  pending: Clock3,
  processing: LoaderCircle,
  active: CheckCircle2,
  withdrawn: XCircle,
};

export function StatusBadge({ status }) {
  const Icon = statusIcons[status] || Clock3;
  return (
    <span className={`status-badge status-${status || "pending"}`}>
      <Icon size={14} /> {statusNames[status] || status || "Pending"}
    </span>
  );
}

export function PageHeader({ eyebrow, title, description, action }) {
  return (
    <div className="page-header">
      <div>
        {eyebrow && <div className="eyebrow">{eyebrow}</div>}
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {action && <div className="page-action">{action}</div>}
    </div>
  );
}

export function LoadingState() {
  return <div className="loading-state"><LoaderCircle className="spin" /> Loading workspace…</div>;
}

export function Notice({ children, tone = "error" }) {
  if (!children) return null;
  return <div className={`notice notice-${tone}`} role="status">{children}</div>;
}

export function EmptyState({ title, detail }) {
  return <div className="empty-state"><div className="empty-mark">—</div><strong>{title}</strong><span>{detail}</span></div>;
}
