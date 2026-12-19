import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";
import { LoadingState } from "./components/Shared.jsx";
import SignIn from "./components/SignIn.jsx";
import Shell from "./components/Shell.jsx";
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const Inventory = lazy(() => import("./pages/Inventory.jsx"));
const Consents = lazy(() => import("./pages/Consents.jsx"));
const Requests = lazy(() => import("./pages/Requests.jsx"));
const RequestDetails = lazy(() => import("./pages/RequestDetails.jsx"));
const Audit = lazy(() => import("./pages/Audit.jsx"));

export default function App() {
  const { user, loading } = useAuth();
  if (loading) return <LoadingState />;
  if (!user) return <SignIn />;
  return <Suspense fallback={<LoadingState />}>
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Navigate to={user.role === "customer" ? "/portal" : "/dashboard"} replace />} />
        <Route path="/dashboard" element={user.role === "customer" ? <Navigate to="/portal" replace /> : <Dashboard />} />
        <Route path="/inventory" element={user.role === "customer" ? <Navigate to="/portal" replace /> : <Inventory />} />
        <Route path="/consents" element={user.role === "customer" ? <Navigate to="/portal" replace /> : <Consents />} />
        <Route path="/requests" element={<Requests />} />
        <Route path="/requests/:requestId" element={<RequestDetails />} />
        <Route path="/audit" element={user.role === "customer" ? <Navigate to="/portal" replace /> : <Audit />} />
        <Route path="/portal" element={<Consents portal />} />
        <Route path="*" element={<Navigate to={user.role === "customer" ? "/portal" : "/dashboard"} replace />} />
      </Route>
    </Routes>
  </Suspense>;
}
