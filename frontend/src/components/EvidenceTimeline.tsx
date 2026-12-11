import { useState } from "react";
import type { Evidence } from "../api/types";

export function EvidenceTimeline({items, highlightedId}: {items:Evidence[]; highlightedId:string|null}) {
  const [source,setSource] = useState("all");
  const filtered = source === "all" ? items : items.filter(item => item.source === source);
  return <section className="panel"><h2>Evidence timeline</h2>
    <label>Filter <select value={source} onChange={event => setSource(event.target.value)}><option>all</option><option>metric</option><option>log</option><option>event</option></select></label>
    {filtered.map(item => <article id={`evidence-${item.id}`} key={item.id} className={`evidence-item mono ${highlightedId === item.id ? "highlight" : ""}`}><strong>{item.id}</strong> <span>{item.source}</span><p>{item.summary}</p>{item.excerpt && <pre className="evidence-excerpt">{item.excerpt}</pre>}</article>)}
  </section>;
}
