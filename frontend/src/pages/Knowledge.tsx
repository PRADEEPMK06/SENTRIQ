import { useState } from "react";

type Runbook = {
  name: string;
  symptom: string;
  cause: string;
  evidence: string;
  response: string;
};

const runbooks: Runbook[] = [
  {
    name: "OOMKilled",
    symptom: "A container restarts and its last termination reason is OOMKilled.",
    cause: "Memory usage exceeded the container limit, so the kernel killed the process. A memory leak, traffic spike, or undersized limit can trigger this.",
    evidence: "Check the pod's last termination reason, restart count, previous container logs, and memory usage over time.",
    response: "Compare observed use with requests and limits. Investigate recent changes or memory growth, then fix leaks or right-size the limit while checking node capacity.",
  },
  {
    name: "CrashLoopBackOff",
    symptom: "A pod starts and exits repeatedly; Kubernetes increases the delay before each retry.",
    cause: "CrashLoopBackOff is the retry backoff, not the root cause. The process may exit because of invalid configuration, a missing environment value, or a failed startup dependency.",
    evidence: "Inspect the previous container logs, pod events, exit code, and the command and environment used by the container.",
    response: "Use the first startup error in the previous logs to correct the command, configuration, or dependency. Then verify the pod stays ready after restart.",
  },
  {
    name: "ImagePullBackOff",
    symptom: "The pod cannot start because its container image is not available locally.",
    cause: "Kubernetes could not fetch the configured image. A misspelled image name or tag, registry authentication, or registry connectivity can cause this.",
    evidence: "Read the pod events for ErrImagePull details and check the exact image reference and configured image pull secrets.",
    response: "Correct the image name and tag, make sure the image exists for the node architecture, and configure valid registry credentials or network access.",
  },
  {
    name: "HTTP 5xx after a deploy",
    symptom: "Requests return HTTP 500 or another 5xx even though pods may be running and ready.",
    cause: "The application or an upstream dependency is returning a server error. A separate health endpoint can still pass; for example, Watchshop's /healthz can pass while / returns 500.",
    evidence: "Compare the failing route with probe results, inspect application and proxy logs, and check recent releases and dependency errors.",
    response: "Identify the failing request or dependency, fix the release or configuration, and roll back if service recovery is urgent.",
  },
  {
    name: "Readiness probe failure",
    symptom: "The pod runs but remains NotReady and is removed from the Service's available endpoints.",
    cause: "The readiness probe is not succeeding. An incorrect probe path or port, slow startup, or an unavailable required dependency can keep a healthy process out of service.",
    evidence: "Check pod events and the probe's configured path, port, delay, timeout, and failure threshold; inspect the Service endpoints.",
    response: "Make the probe match the application's real readiness endpoint and port. Allow enough startup time and verify the endpoint before restoring traffic.",
  },
  {
    name: "Replicas scaled to zero",
    symptom: "A Deployment has zero desired replicas and no pods are created.",
    cause: "The controller is following a replica count of zero; it is not necessarily a crash or node failure. A manual scale, manifest, or autoscaler configuration may have set it.",
    evidence: "Check the Deployment's desired replica count, recent rollout history, autoscaler configuration, and change events.",
    response: "Restore the intended replica count and correct the source of the zero value so the next apply or scaling action does not set it again.",
  },
  {
    name: "Node pressure",
    symptom: "Pods are evicted or cannot be scheduled, and the node reports a pressure condition.",
    cause: "The node is short of a resource such as memory, disk space, or process IDs. The kubelet may evict pods or reject new work to protect the node.",
    evidence: "Inspect node conditions and events, pod eviction messages, and available node and workload resource metrics.",
    response: "Find the workloads consuming the constrained resource, reduce or right-size them, clean up disk usage when applicable, or add node capacity.",
  },
  {
    name: "Network latency or timeouts",
    symptom: "Requests are slow or time out even when pods appear healthy.",
    cause: "The delay can come from DNS resolution, the path between services, a restrictive NetworkPolicy, an overloaded dependency, or an external service.",
    evidence: "Compare request latency across services, check DNS and Service endpoints, review NetworkPolicies, and inspect dependency or ingress errors.",
    response: "Trace the slow request to the first delayed hop, then fix the affected network rule, service, or dependency. Avoid changing pod resources until evidence points to resource pressure.",
  },
];

export function Knowledge() {
  const [query, setQuery] = useState("");
  const normalizedQuery = query.trim().toLowerCase();
  const filteredRunbooks = runbooks.filter((runbook) =>
    Object.values(runbook).some((value) => value.toLowerCase().includes(normalizedQuery)),
  );

  return (
    <main>
      <h1>Knowledge</h1>
      <p>Common Kubernetes failure guides. Confirm the cause with cluster evidence before changing workloads.</p>
      <input
        aria-label="Search runbooks"
        placeholder="Search errors, symptoms, or causes"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
      />
      {filteredRunbooks.length ? (
        filteredRunbooks.map((runbook) => (
          <article className="panel" key={runbook.name}>
            <h2>{runbook.name}</h2>
            <p><strong>Symptom:</strong> {runbook.symptom}</p>
            <p><strong>Why it happens:</strong> {runbook.cause}</p>
            <p><strong>What to check:</strong> {runbook.evidence}</p>
            <p><strong>How to respond:</strong> {runbook.response}</p>
          </article>
        ))
      ) : (
        <p role="status">No runbooks match that search. Search an error name, symptom, or cause.</p>
      )}
    </main>
  );
}
