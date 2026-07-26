"""Independent case processing with safe failure records."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from .models import ProcessingStatus, StructuredReview
from .provider import ProviderReviewError, ReviewProvider
from .task_pack import TaskPack
from .validation import ReviewValidationError, load_schema, validate_review


def run_batch(task_pack: TaskPack, provider: ReviewProvider) -> list[StructuredReview]:
    schema = load_schema(task_pack.root / "review.schema.json")
    results: list[StructuredReview] = []
    for case in task_pack.cases:
        if not case.image_path.is_file():
            results.append(_failure(case.case_id, ProcessingStatus.INPUT_ERROR, "Image file is missing or unreadable."))
            continue
        raw_review: Mapping[str, object] | None = None
        try:
            raw_review = provider.review(task_pack, case, case.image_path)
            validate_review(
                raw_review,
                expected_case_id=case.case_id,
                allowed_source_ids=task_pack.allowed_source_ids(case),
                schema=schema,
            )
            results.append(StructuredReview.from_dict(dict(raw_review)))
        except ProviderReviewError as error:
            results.append(_failure(case.case_id, ProcessingStatus.PROVIDER_ERROR, str(error), error.metadata))
        except (ReviewValidationError, ValueError, TypeError, KeyError) as error:
            metadata = raw_review.get("operational_metadata") if isinstance(raw_review, Mapping) else None
            safe_metadata = dict(metadata) if isinstance(metadata, Mapping) else None
            if safe_metadata is not None:
                safe_metadata["status"] = "invalid_review"
                attempts = safe_metadata.get("attempts")
                if isinstance(attempts, list) and attempts and isinstance(attempts[-1], Mapping):
                    copied_attempts = [dict(attempt) for attempt in attempts if isinstance(attempt, Mapping)]
                    copied_attempts[-1]["status"] = "invalid_review"
                    safe_metadata["attempts"] = copied_attempts
            results.append(
                _failure(
                    case.case_id,
                    ProcessingStatus.PROVIDER_ERROR,
                    f"Provider returned invalid review: {error}",
                    safe_metadata,
                )
            )
        except Exception as error:
            results.append(_failure(case.case_id, ProcessingStatus.PROVIDER_ERROR, f"Provider failed: {error}"))
    return results


def write_reviews(reviews: list[StructuredReview], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as output:
        for review in reviews:
            output.write(json.dumps(review.to_dict(), ensure_ascii=False) + "\n")


def _failure(
    case_id: str, status: ProcessingStatus, reason: str, metadata: dict[str, object] | None = None
) -> StructuredReview:
    return StructuredReview(
        case_id=case_id,
        processing_status=status,
        verdict=None,
        summary="Review could not be completed safely.",
        issues=[],
        unverifiable_checks=[],
        blocking_reason=reason,
        operational_metadata=metadata,
    )
