const stages = ["Detect","Correlate","Analyse","Approve","Execute","Verify"];
export function StageTracker({current}: {current:string}) {
  return <div className="stage-track" aria-label="Incident stages">{stages.map(stage => <span key={stage} className={`stage ${stage.toLowerCase() === current.toLowerCase() ? "current" : ""}`}>{stage}</span>)}</div>;
}
