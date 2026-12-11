"""Log line parsing, multi-line grouping and template extraction.

The template extractor masks variable tokens (numbers, ids, addresses, paths) so thousands of
raw lines collapse into a handful of recurring patterns. It has no third-party dependency.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import OrderedDict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

_RFC3339 = re.compile(r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?(?:Z|[+-]\d{2}:?\d{2})?)\s+")
_LEVEL = re.compile(
    r"\b(FATAL|CRITICAL|PANIC|ERROR|ERR|WARN(?:ING)?|INFO|DEBUG|TRACE)\b", re.IGNORECASE
)
_CONTINUATION = re.compile(
    r"^(\s+\S|Caused by:|\.\.\. \d+ more|goroutine \d+|\s*at\s|\s*File \")"
)
_EXCEPTION_LINE = re.compile(r"^[\w.]+(Error|Exception|Interrupt|Exit)\b")
_MASKS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"), "<UUID>"),
    (re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b"), "<IP>"),
    (re.compile(r"\b0x[0-9a-fA-F]+\b"), "<HEX>"),
    (re.compile(r"\b[0-9a-fA-F]{12,}\b"), "<HEX>"),
    (re.compile(r"(?<![\w/])/(?:[\w.\-]+/)+[\w.\-]*"), "<PATH>"),
    (re.compile(r"\b\d+(?:\.\d+)?(?:ms|s|m|h|kb|mb|gb|b)?\b", re.IGNORECASE), "<N>"),
)
_LEVEL_ALIASES = {
    "ERR": "ERROR",
    "WARNING": "WARN",
    "CRITICAL": "FATAL",
    "PANIC": "FATAL",
    "TRACE": "DEBUG",
}
_JSON_MESSAGE_KEYS = ("msg", "message", "error", "err", "log")
_JSON_LEVEL_KEYS = ("level", "severity", "lvl", "levelname")
_JSON_TIME_KEYS = ("ts", "time", "timestamp", "@timestamp")


@dataclass(frozen=True)
class LogLine:
    """One logical log record (a stack trace is folded into a single record)."""

    timestamp: datetime
    level: str
    message: str
    template: str
    template_id: str
    container: str = ""
    previous: bool = False


@dataclass(frozen=True)
class TemplateStat:
    """Aggregate of every record that shares a template."""

    template_id: str
    template: str
    level: str
    count: int
    first_seen: datetime
    last_seen: datetime
    sample: str


def parse_timestamp(value: Any, default: datetime) -> datetime:
    """Parse RFC3339-like or epoch values, always returning an aware UTC datetime."""
    if isinstance(value, (int, float)):
        seconds = value / 1000 if value > 1e11 else value
        try:
            return datetime.fromtimestamp(seconds, UTC)
        except (OverflowError, OSError, ValueError):
            return default
    if isinstance(value, str):
        text = value.strip().replace(",", ".")
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        # datetime.fromisoformat handles at most microseconds; trim nanosecond precision.
        text = re.sub(r"(\.\d{6})\d+", r"\1", text)
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError:
            return default
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return default


def make_template(message: str) -> str:
    """Replace variable tokens so recurring events share one template."""
    first_line = message.strip().splitlines()[0] if message.strip() else ""
    text = first_line[:400]
    for pattern, token in _MASKS:
        text = pattern.sub(token, text)
    return re.sub(r"\s+", " ", text).strip()


def template_id(template: str) -> str:
    return hashlib.sha1(template.encode(), usedforsecurity=False).hexdigest()[:10]


def normalise_level(level: str | None) -> str:
    if not level:
        return "INFO"
    upper = level.strip().upper()
    return _LEVEL_ALIASES.get(upper, upper) if upper else "INFO"


def _from_json(text: str, default: datetime) -> tuple[datetime, str, str] | None:
    if not text.startswith("{"):
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    message = next((str(data[k]) for k in _JSON_MESSAGE_KEYS if k in data), text)
    level = next((str(data[k]) for k in _JSON_LEVEL_KEYS if k in data), "")
    if "error" in data and message != str(data["error"]):
        message = f"{message}: {data['error']}"
    stamp = next((data[k] for k in _JSON_TIME_KEYS if k in data), None)
    return parse_timestamp(stamp, default), normalise_level(level), message


def parse_line(raw: str, default_time: datetime) -> tuple[datetime, str, str]:
    """Return (timestamp, level, message) for one physical line.

    Handles the `kubectl logs --timestamps` prefix, an in-line timestamp, and JSON logs.
    """
    text = raw.rstrip("\r\n")
    stamp = default_time
    match = _RFC3339.match(text)
    if match:
        stamp = parse_timestamp(match.group(1), default_time)
        text = text[match.end():]
    as_json = _from_json(text.strip(), stamp)
    if as_json is not None:
        return as_json
    inner = _RFC3339.match(text)
    if inner:
        stamp = parse_timestamp(inner.group(1), stamp)
        text = text[inner.end():]
    level_match = _LEVEL.search(text[:120])
    level = normalise_level(level_match.group(1)) if level_match else "INFO"
    return stamp, level, text


def parse_logs(
    raw_text: str,
    default_time: datetime,
    *,
    container: str = "",
    previous: bool = False,
    max_records: int = 2000,
) -> list[LogLine]:
    """Parse a container log blob into records, folding stack traces into one record."""
    records: list[list[Any]] = []
    for physical in raw_text.splitlines():
        if not physical.strip():
            continue
        stamp, level, message = parse_line(physical, default_time)
        stripped = _RFC3339.sub("", physical, count=1)
        in_traceback = bool(records) and records[-1][2].startswith("Traceback")
        folds = _CONTINUATION.match(stripped) or (
            in_traceback and "\n" in records[-1][2] and _EXCEPTION_LINE.match(message)
        )
        if records and folds and not _RFC3339.match(stripped):
            records[-1][2] += "\n" + message
            if records[-1][1] == "INFO" and re.search(r"Traceback|Exception|panic", message):
                records[-1][1] = "ERROR"
            continue
        records.append([stamp, level, message])
    lines = []
    for stamp, level, message in records[-max_records:]:
        if re.search(r"^(Traceback|panic:|goroutine \d+)", message, re.MULTILINE) and level == "INFO":
            level = "ERROR"
        template = make_template(message)
        lines.append(
            LogLine(stamp, level, message, template, template_id(template), container, previous)
        )
    return lines


def summarise_templates(lines: list[LogLine]) -> list[TemplateStat]:
    """Group records by template and order them by severity then frequency."""
    groups: OrderedDict[str, list[LogLine]] = OrderedDict()
    for line in lines:
        groups.setdefault(line.template_id, []).append(line)
    rank = {"FATAL": 0, "ERROR": 1, "WARN": 2, "INFO": 3, "DEBUG": 4}
    stats = []
    for tid, group in groups.items():
        worst = min(group, key=lambda item: rank.get(item.level, 3))
        stats.append(
            TemplateStat(
                template_id=tid,
                template=group[0].template,
                level=worst.level,
                count=len(group),
                first_seen=min(item.timestamp for item in group),
                last_seen=max(item.timestamp for item in group),
                sample=group[0].message,
            )
        )
    stats.sort(key=lambda s: (rank.get(s.level, 3), -s.count))
    return stats
