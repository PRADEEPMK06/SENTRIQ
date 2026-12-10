import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { clearToken, clusterStatus, token } from "./api/client";
import "./styles/global.css";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { ThemeToggle } from "./components/ThemeToggle";
import { Login } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { Incident } from "./pages/Incident";
import { Knowledge } from "./pages/Knowledge";
import { Audit } from "./pages/Audit";
import { ConnectCluster } from "./pages/ConnectCluster";
import { ChangePassword } from "./pages/ChangePassword";

const queryClient = new QueryClient();

function Sidebar() {
  return (
    <aside className="sidebar">
      <NavLink className="brand" to="/" aria-label="SENTRIQ home">
        <span className="brand-mark">S</span>
        <span><strong>SENTRIQ</strong><small>CLUSTER OPERATIONS</small></span>
      </NavLink>
      <p className="sidebar-label">WORKSPACE</p>
      <nav className="sidebar-nav" aria-label="Main navigation">
        <NavLink to="/" end><span className="nav-icon" aria-hidden="true">▦</span>Overview</NavLink>
        <NavLink to="/cluster"><span className="nav-icon" aria-hidden="true">◎</span>Connect cluster</NavLink>
        <NavLink to="/knowledge"><span className="nav-icon" aria-hidden="true">▤</span>Knowledge</NavLink>
        <NavLink to="/audit"><span className="nav-icon" aria-hidden="true">≋</span>Audit logs</NavLink>
      </nav>
      <div className="sidebar-footer">
        <span className="sidebar-footer-icon" aria-hidden="true">i</span>
        <div><strong>Evidence first</strong><small>Live Kubernetes data</small></div>
      </div>
    </aside>
  );
}

function AppHeader() {
  const status = useQuery({ queryKey: ["cluster-status"], queryFn: clusterStatus, refetchInterval: 15000 });
  const connected = status.data?.connected === true;
  const hasSession = Boolean(token());
  const unavailableSources = status.data?.checks.filter((check) => (
    (check.id === "prometheus" || check.id === "loki") && check.status === "failed"
  )).length ?? 0;
  const statusClass = !connected ? "disconnected" : unavailableSources ? "degraded" : "connected";
  const statusText = status.isLoading
    ? "Checking cluster"
    : !connected
      ? "Cluster offline"
      : unavailableSources
        ? `Kubernetes connected · ${unavailableSources} sources unavailable`
        : "Kubernetes connected";

  return (
    <header className="app-header">
      <div className="header-context">
        <span className={`connection-dot ${statusClass}`} />
        <div>
          <strong>{status.data?.active_context ?? "Cluster context"}</strong>
          <small role="status">{statusText}</small>
        </div>
      </div>
      <div className="header-actions">
        {status.data?.execution_mode === "observe" && <span className="mode-indicator observe">Observe mode</span>}
        <ThemeToggle />
        {hasSession
          ? <button className="account-button" type="button" onClick={() => { clearToken(); window.location.assign("/login"); }}>
              <span className="account-avatar">O</span><span>Sign out</span>
            </button>
          : <NavLink className="account-button" to="/login"><span className="account-avatar">?</span><span>Sign in</span></NavLink>}
      </div>
    </header>
  );
}

function App() {
  return (
    <BrowserRouter>
      <div className="app-shell">
        <Sidebar />
        <div className="app-main">
          <AppHeader />
          <Routes>
            <Route path="/login" element={<Login />} />
            <Route path="/change-password" element={<ChangePassword />} />
            <Route path="/" element={<ProtectedRoute><Overview /></ProtectedRoute>} />
            <Route path="/cluster" element={<ConnectCluster />} />
            <Route path="/incidents/:id" element={<ProtectedRoute><Incident /></ProtectedRoute>} />
            <Route path="/knowledge" element={<Knowledge />} />
            <Route path="/audit" element={<ProtectedRoute><Audit /></ProtectedRoute>} />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  );
}

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}><App /></QueryClientProvider>
  </React.StrictMode>,
);
