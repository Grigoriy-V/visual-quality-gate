"""Narrow contract that provider-specific adapters must implement."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .artifacts import aggregate_attempt_metadata, is_transient_attempt
from .task_pack import Case, TaskPack


MAX_PROVIDER_ATTEMPTS = 2


class ProviderReviewError(RuntimeError):
    """A safe provider failure with optional normalized attempt metadata."""

    def __init__(self, message: str, metadata: Mapping[str, Any] | None = None) -> None:
        super().__init__(message)
        self.metadata = dict(metadata) if metadata is not None else None


@dataclass(frozen=True)
class ProviderAttemptResult:
    value: Any
    metadata: Mapping[str, Any]


def execute_with_retry(call: Callable[[int], ProviderAttemptResult]) -> tuple[Any, dict[str, Any]]:
    """Execute at most two attempts and aggregate their normalized metadata."""
    attempts: list[Mapping[str, Any]] = []
    for attempt_number in range(1, MAX_PROVIDER_ATTEMPTS + 1):
        try:
            result = call(attempt_number)
        except ProviderReviewError as error:
            metadata = dict(error.metadata or {})
            metadata.setdefault("attempt", attempt_number)
            metadata.setdefault("status", "provider_error")
            attempts.append(metadata)
            if attempt_number < MAX_PROVIDER_ATTEMPTS and is_transient_attempt(metadata):
                continue
            raise ProviderReviewError(str(error), aggregate_attempt_metadata(attempts)) from None
        metadata = dict(result.metadata)
        metadata.setdefault("attempt", attempt_number)
        metadata.setdefault("status", "completed")
        attempts.append(metadata)
        return result.value, aggregate_attempt_metadata(attempts)
    raise AssertionError("Retry loop must return or raise")


class ReviewProvider(Protocol):
    def review(self, task_pack: TaskPack, case: Case, image_path: Path) -> Mapping[str, Any]: ...
