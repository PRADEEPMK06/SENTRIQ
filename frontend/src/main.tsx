import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { clusterStatus } from "./api/client";
import "./styles/global.css";
import { Login } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { Incident } from "./pages/Incident";
import { Knowledge } from "./pages/Knowledge";
import { Audit } from "./pages/Audit";
import { ConnectCluster } from "./pages/ConnectCluster";
import { ChangePassword } from "./pages/ChangePassword";
const queryClient=new QueryClient();
function TopBar(){const status=useQuery({queryKey:["cluster-status"],queryFn:clusterStatus,refetchInterval:15000});const connected=status.data?.connected===true;return <nav><strong>SENTRIQ</strong><NavLink to="/">Overview</NavLink><NavLink to="/cluster">Connect cluster</NavLink><NavLink to="/knowledge">Knowledge</NavLink><NavLink to="/audit">Audit</NavLink><span className={`top-status ${connected?"connected":"disconnected"}`} role="status">{status.isLoading?"Checking cluster":connected?"Cluster connected":"Cluster offline"}</span>{status.data?.execution_mode==="observe"&&<span className="mode-indicator observe">Observe mode</span>}</nav>}
function App(){return <BrowserRouter><div className="shell"><TopBar/><Routes><Route path="/login" element={<Login/>}/><Route path="/change-password" element={<ChangePassword/>}/><Route path="/" element={<Overview/>}/><Route path="/cluster" element={<ConnectCluster/>}/><Route path="/incidents/:id" element={<Incident/>}/><Route path="/knowledge" element={<Knowledge/>}/><Route path="/audit" element={<Audit/>}/></Routes></div></BrowserRouter>}
ReactDOM.createRoot(document.getElementById("root")!).render(<React.StrictMode><QueryClientProvider client={queryClient}><App/></QueryClientProvider></React.StrictMode>);
