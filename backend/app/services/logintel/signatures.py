"""Known failure signatures matched against log text.

Each signature maps a log pattern to a probable cause, a fix and a runbook. They are
deterministic and high precision; the LLM (when configured) only explains their output.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Signature:
    id: str
    title: str
    category: str
    severity: str  # low | medium | critical
    pattern: re.Pattern[str]
    cause: str
    action: str
    runbook: str = ""
    weight: float = 0.6


def _sig(
    sid: str, title: str, category: str, severity: str, pattern: str, cause: str, action: str,
    runbook: str = "", weight: float = 0.6,
) -> Signature:
    return Signature(sid, title, category, severity, re.compile(pattern, re.IGNORECASE), cause, action, runbook, weight)


SIGNATURES: tuple[Signature, ...] = (
    _sig("oom_runtime", "Out of memory in application", "resources", "critical",
         r"OutOfMemoryError|java\.lang\.OutOfMemory|MemoryError|JavaScript heap out of memory|"
         r"fatal error: runtime: out of memory|Cannot allocate memory|Killed process \d+",
         "The application exhausted its memory.",
         "Raise the container memory limit or fix the memory leak; check heap settings.",
         "OOMKilled", 0.8),
    _sig("conn_refused", "Dependency connection refused", "dependency", "critical",
         r"connection refused|ECONNREFUSED|connect: connection refused|Connection refused",
         "A dependency (database, cache or upstream service) refused connections.",
         "Check that the target service is running, its Service/endpoints exist and the port is right.",
         "CrashLoopBackOff", 0.7),
    _sig("dns_failure", "DNS resolution failure", "network", "critical",
         r"no such host|Temporary failure in name resolution|Name or service not known|"
         r"getaddrinfo (ENOTFOUND|EAI_AGAIN)|could not resolve host|UnknownHostException",
         "The workload cannot resolve a hostname.",
         "Verify the service name/namespace, CoreDNS health and network policies.",
         "NetworkLatency", 0.7),
    _sig("auth_failure", "Authentication or credential failure", "config", "critical",
         r"password authentication failed|authentication failed|access denied for user|"
         r"invalid (api key|credentials|token)|401 unauthorized|SASL authentication failed",
         "Credentials supplied to a dependency were rejected.",
         "Check the Secret the pod mounts, rotate or correct the credentials, then restart.",
         "CrashLoopBackOff", 0.7),
    _sig("permission_denied", "Permission denied", "config", "medium",
         r"permission denied|EACCES|forbidden: |is forbidden|operation not permitted",
         "The process lacks permission for a file or API call.",
         "Check securityContext (runAsUser, fsGroup), volume permissions and RBAC.",
         "CrashLoopBackOff", 0.55),
    _sig("missing_config", "Missing file or configuration", "config", "critical",
         r"no such file or directory|missing required (env|config)|environment variable .* (not set|required)|"
         r"config(uration)? (file )?not found|KeyError: '[A-Z_]{3,}'",
         "A required file, ConfigMap key or environment variable is missing.",
         "Verify the ConfigMap/Secret exists, is mounted and contains the expected keys.",
         "CrashLoopBackOff", 0.65),
    _sig("port_in_use", "Port already in use", "config", "medium",
         r"address already in use|EADDRINUSE|bind: address already in use",
         "The process cannot bind its listening port.",
         "Check for a duplicate container or sidecar using the same port.",
         "CrashLoopBackOff", 0.7),
    _sig("tls_error", "TLS or certificate error", "network", "medium",
         r"x509:|certificate (has expired|verify failed|signed by unknown)|SSL(Error|_ERROR)|tls: ",
         "A TLS handshake failed because of an invalid, expired or untrusted certificate.",
         "Renew or correct the certificate and make sure the CA bundle is trusted.",
         "", 0.6),
    _sig("disk_full", "No space left on device", "resources", "critical",
         r"no space left on device|ENOSPC|disk quota exceeded",
         "The container or node ran out of disk space.",
         "Free space, clean logs/temp data, or raise the volume/ephemeral-storage size.",
         "NodePressure", 0.8),
    _sig("fd_limit", "Too many open files", "resources", "medium",
         r"too many open files|EMFILE",
         "The process hit its open-file limit.",
         "Fix the file/socket leak or raise the nofile ulimit.",
         "", 0.7),
    _sig("timeout", "Timeouts calling a dependency", "network", "medium",
         r"timed? ?out|deadline exceeded|context deadline|ETIMEDOUT|i/o timeout|upstream request timeout",
         "Calls to a dependency are timing out.",
         "Check the dependency's health and latency, network policies and timeout settings.",
         "NetworkLatency", 0.5),
    _sig("upstream_5xx", "Upstream returned 5xx", "application", "medium",
         r"\b50[0234]\b.*(bad gateway|unavailable|timeout|internal server error)|"
         r"upstream .* (502|503|504)|HTTP/\d\.\d\"? 5\d\d",
         "An upstream service is returning server errors.",
         "Inspect the upstream workload's logs and recent deployments; consider a rollback.",
         "HTTP5xxAfterBadDeploy", 0.5),
    _sig("unhandled_exception", "Unhandled exception or crash", "application", "critical",
         r"Traceback \(most recent call last\)|panic: |Unhandled(Promise)?Rejection|"
         r"Exception in thread|Segmentation fault|SIGSEGV|fatal error:|core dumped",
         "The application crashed with an unhandled exception.",
         "Read the stack trace to find the failing call; roll back the release if it is new.",
         "CrashLoopBackOff", 0.6),
    _sig("db_error", "Database error", "dependency", "critical",
         r"too many connections|deadlock detected|could not connect to server|"
         r"database .* does not exist|relation .* does not exist|connection pool (exhausted|timeout)",
         "The database is unreachable, overloaded or missing expected objects.",
         "Check database health, connection limits, pool size and pending migrations.",
         "", 0.7),
    _sig("probe_failed", "Health probe failing", "health", "medium",
         r"(readiness|liveness|startup) probe failed",
         "Kubernetes health probes are failing.",
         "Check the probe path/port/timeouts and whether the app is actually serving.",
         "CrashLoopBackOff", 0.55),
)


@dataclass(frozen=True)
class SignatureMatch:
    signature: Signature
    count: int
    first_line: str


def match_signatures(messages: list[str]) -> list[SignatureMatch]:
    """Return every signature that matches at least one message, most frequent first."""
    matches: list[SignatureMatch] = []
    for signature in SIGNATURES:
        hits = [m for m in messages if signature.pattern.search(m)]
        if hits:
            matches.append(SignatureMatch(signature, len(hits), hits[0]))
    matches.sort(key=lambda m: (-m.signature.weight, -m.count))
    return matches
