import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { incidentDetail, me } from "../api/client";
import { StageTracker } from "../components/StageTracker";
import { EvidenceTimeline } from "../components/EvidenceTimeline";
import { HypothesisList } from "../components/HypothesisList";
import { RemediationPanel } from "../components/RemediationPanel";
export function Incident() { const {id}=useParams(); const [highlighted,setHighlighted]=useState<string|null>(null); const detail=useQuery({queryKey:["incident",id],queryFn:()=>incidentDetail(Number(id))}); const role=useQuery({queryKey:["me"],queryFn:me}); if(detail.isLoading)return <p>Loading incident...</p>; if(detail.isError||!detail.data)return <p role="alert">Unable to load incident</p>; const incident=detail.data; const chip=(evidenceId:string)=>{setHighlighted(evidenceId);document.getElementById(`evidence-${evidenceId}`)?.scrollIntoView({behavior:"smooth",block:"center"});}; return <main><StageTracker current={incident.status}/><h1>{incident.title}</h1>{incident.summary && <p className="incident-summary">{incident.summary}</p>}{incident.occurrence_count !== undefined && incident.occurrence_count > 1 && <p className="muted">Seen in {incident.occurrence_count} scans{incident.last_seen ? `, last at ${new Date(incident.last_seen).toLocaleString()}` : ""}.</p>}<div className="command-view"><EvidenceTimeline items={incident.evidence} highlightedId={highlighted}/><HypothesisList items={incident.hypotheses} onChip={chip}/><RemediationPanel role={role.data?.role||"viewer"} suggestedAction={incident.hypotheses[0]?.suggested_action||"Manual action required"}/></div></main>; }
