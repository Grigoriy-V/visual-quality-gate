"""Typed review records shared by all provider adapters."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class ProcessingStatus(StrEnum):
    COMPLETED = "completed"
    INPUT_ERROR = "input_error"
    PROVIDER_ERROR = "provider_error"


class Verdict(StrEnum):
    SHIP = "ship"
    REJECT = "reject"
    HUMAN_REVIEW = "human_review"
    UNSUPPORTED = "unsupported"


@dataclass(frozen=True)
class Issue:
    severity: str
    observation: str
    source_ids: list[str]
    why_it_matters: str
    suggested_fix: str


@dataclass(frozen=True)
class UnverifiableCheck:
    check_id: str
    reason: str
    blocking: bool = False


@dataclass(frozen=True)
class StructuredReview:
    case_id: str
    processing_status: ProcessingStatus
    verdict: Verdict | None
    summary: str
    issues: list[Issue]
    unverifiable_checks: list[UnverifiableCheck]
    blocking_reason: str | None
    operational_metadata: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "StructuredReview":
        return cls(
            case_id=value["case_id"],
            processing_status=ProcessingStatus(value["processing_status"]),
            verdict=Verdict(value["verdict"]) if value["verdict"] is not None else None,
            summary=value["summary"],
            issues=[Issue(**issue) for issue in value["issues"]],
            unverifiable_checks=[UnverifiableCheck(**check) for check in value["unverifiable_checks"]],
            blocking_reason=value["blocking_reason"],
            operational_metadata=value.get("operational_metadata"),
        )
