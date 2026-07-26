from pathlib import Path

from visual_quality_gate.artifacts import (
    aggregate_attempt_metadata,
    append_raw_error,
    is_transient_attempt,
    safe_error_message,
)
from visual_quality_gate.provider import ProviderAttemptResult, ProviderReviewError, execute_with_retry


def test_attempt_metadata_preserves_attempts_and_totals() -> None:
    metadata = aggregate_attempt_metadata(
        [
            {"case_id": "demo-cal-01", "attempt": 1, "runtime_seconds": 1.5, "cost_usd": 0.01, "status": "retry"},
            {"case_id": "demo-cal-01", "attempt": 2, "runtime_seconds": 2.0, "cost_usd": 0.02, "status": "completed"},
        ]
    )

    assert metadata["runtime_seconds"] == 3.5
    assert metadata["cost_usd"] == 0.03
    assert len(metadata["attempts"]) == 2


def test_retry_and_safe_error_helpers(tmp_path: Path) -> None:
    assert is_transient_attempt({"http_status": 429})
    assert not is_transient_attempt({"http_status": 400})
    assert safe_error_message("  short\nmessage  ") == "short message"

    path = tmp_path / "raw_responses.jsonl"
    append_raw_error({"case_id": "demo-cal-01", "attempt": 1, "error_message": "safe"}, path)
    assert "safe" in path.read_text(encoding="utf-8")


def test_retry_reuses_generic_attempt_handling() -> None:
    calls: list[int] = []

    def call(attempt: int) -> ProviderAttemptResult:
        calls.append(attempt)
        if attempt == 1:
            raise ProviderReviewError("temporary", {"http_status": 429, "runtime_seconds": 1.0})
        return ProviderAttemptResult("review", {"runtime_seconds": 2.0, "cost_usd": 0.01})

    value, metadata = execute_with_retry(call)

    assert value == "review"
    assert calls == [1, 2]
    assert metadata["runtime_seconds"] == 3.0
    assert len(metadata["attempts"]) == 2
