import type { Role } from "../api/types";
export function RemediationPanel({role,suggestedAction}: {role:Role;suggestedAction:string}) {
  return <section className="panel"><h2>Remediation</h2><p>{suggestedAction}</p><pre>namespace default\nreplicas: policy checked</pre>{role==="approver" && <><button>Approve</button><button>Reject</button></>}</section>;
}
