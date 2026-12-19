import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  Activity, Archive, Bell, ChevronDown, CircleUserRound, ClipboardCheck,
  Database, LayoutDashboard, LogOut, ShieldCheck, UserRound, Users,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";

const navItems = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard, roles: ["admin", "auditor"] },
  { to: "/inventory", label: "Data inventory", icon: Database, roles: ["admin", "auditor"] },
  { to: "/consents", label: "Consent records", icon: ClipboardCheck, roles: ["admin", "auditor"] },
  { to: "/requests", label: "Erasure requests", icon: Archive, roles: ["admin", "auditor"] },
  { to: "/audit", label: "Audit evidence", icon: Activity, roles: ["admin", "auditor"] },
  { to: "/portal", label: "Privacy portal", icon: UserRound, roles: ["customer"] },
];

const pageNames = {
  "/dashboard": "Overview",
  "/inventory": "Data inventory",
  "/consents": "Consent records",
  "/requests": "Erasure requests",
  "/audit": "Audit evidence",
  "/portal": "Privacy portal",
};

export default function Shell() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const title = pageNames[location.pathname.split("/").slice(0, 2).join("/")] || "Request details";
  const roleLabel = user.role === "admin" ? "Administrator" : user.role === "auditor" ? "Auditor" : "Customer";
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <NavLink to={user.role === "customer" ? "/portal" : "/dashboard"} className="brand brand-dark sidebar-brand">
          <span className="brand-icon"><ShieldCheck size={19} /></span>
          <span>ConsentTrace</span>
        </NavLink>
        <div className="workspace-switch"><span className="workspace-avatar">R</span><span><b>Raju's Store</b><small>Privacy workspace</small></span><ChevronDown size={15} /></div>
        <div className="nav-caption">WORKSPACE</div>
        <nav className="main-nav">
          {navItems.filter((item) => item.roles.includes(user.role)).map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}>
              <Icon size={18} /><span>{label}</span>
              {to === "/requests" && <span className="nav-indicator" />}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="workspace-note"><ShieldCheck size={17} /><span>Privacy workspace<br /><small>Demo data · local instance</small></span></div>
          <button className="user-card" onClick={logout}>
            <span className="user-avatar">{user.role === "customer" ? "A" : user.role === "admin" ? "R" : "O"}</span>
            <span className="user-meta"><b>{user.role === "customer" ? "Ananya Kulkarni" : roleLabel}</b><small>{roleLabel}</small></span>
            <LogOut size={16} />
          </button>
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb"><span>Workspace</span><span className="crumb-slash">/</span><b>{title}</b></div>
          <div className="topbar-right"><span className="environment-pill"><span /> Demo environment</span><button className="icon-button" aria-label="Notifications"><Bell size={18} /></button><span className="top-user"><CircleUserRound size={20} /> {roleLabel}</span></div>
        </header>
        <div className="page-content"><Outlet /></div>
      </main>
    </div>
  );
}
