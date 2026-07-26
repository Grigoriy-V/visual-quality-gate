"""Append-only raw-response, attempt-metric, and retry helpers."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

ATTEMPT_FIELDS = (
    "case_id",
    "attempt",
    "provider",
    "model",
    "status",
    "runtime_seconds",
    "cost_usd",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "thinking_tokens",
    "error_code",
    "error_message",
    "http_status",
    "retryable",
)
ATTEMPT_TOTAL_FIELDS = (
    "runtime_seconds",
    "cost_usd",
    "prompt_tokens",
    "completion_tokens",
    "total_tokens",
    "thinking_tokens",
)


def append_raw_response(response: Mapping[str, Any], path: Path) -> None:
    """Persist one exact provider response body; callers exclude requests/secrets."""
    _append_json(response, path)


def append_raw_error(metadata: Mapping[str, Any], path: Path) -> None:
    """Record a safe failed attempt without serialising a provider exception."""
    _append_json({field: metadata.get(field) for field in ATTEMPT_FIELDS}, path)


def append_attempt_metrics(attempts: Iterable[Mapping[str, Any]], path: Path) -> None:
    for attempt in attempts:
        _append_json({field: attempt.get(field) for field in ATTEMPT_FIELDS}, path)


def aggregate_attempt_metadata(attempts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Keep every attempt while exposing totals on the final review metadata."""
    records = [dict(attempt) for attempt in attempts]
    if not records:
        raise ValueError("At least one attempt is required")
    result = dict(records[-1])
    for field in ATTEMPT_TOTAL_FIELDS:
        values = [record.get(field) for record in records]
        numeric = [value for value in values if isinstance(value, (int, float))]
        result[field] = sum(numeric) if numeric else None
    result["attempts"] = records
    return result


def aggregate_attempts(attempts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(attempts)
    return {
        "call_count": len(records),
        "retry_count": max(0, len(records) - 1),
        "total_runtime_seconds": _sum(records, "runtime_seconds"),
        "total_cost_usd": _sum(records, "cost_usd"),
        "total_prompt_tokens": _sum(records, "prompt_tokens"),
        "total_completion_tokens": _sum(records, "completion_tokens"),
        "total_tokens": _sum(records, "total_tokens"),
    }


def is_transient_attempt(metadata: Mapping[str, Any]) -> bool:
    if metadata.get("retryable") is True:
        return True
    status = metadata.get("http_status")
    return isinstance(status, int) and status in {408, 409, 425, 429, 500, 502, 503, 504}


def safe_error_message(message: object, limit: int = 512) -> str | None:
    if not isinstance(message, str):
        return None
    compact = re.sub(r"\s+", " ", message).strip()
    return compact[:limit] if compact else None


def _sum(records: Iterable[Mapping[str, Any]], field: str) -> int | float | None:
    values = [record.get(field) for record in records]
    numeric = [value for value in values if isinstance(value, (int, float))]
    return sum(numeric) if numeric else None


def _append_json(value: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as output:
        output.write(json.dumps(dict(value), ensure_ascii=False) + "\n")
