import type { Hypothesis } from "../api/types";

export function HypothesisList({items,onChip}: {items:Hypothesis[];onChip:(id:string)=>void}) {
  return <section className="panel"><h2>Hypotheses</h2>{items.map((item,index) =>
    <article key={item.cause}><div className="ring">{Math.round(item.confidence*100)}%</div><h3>{index+1}. {item.cause}</h3><p>{item.reasoning}</p>{item.evidence_ids.map(id => <button className="chip" key={id} onClick={()=>onChip(id)} aria-label={`Show evidence ${id}`}>{id}</button>)}</article>)}</section>;
}
