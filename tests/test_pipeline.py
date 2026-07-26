from pathlib import Path

from visual_quality_gate.models import ProcessingStatus
from visual_quality_gate.provider import ProviderReviewError
from visual_quality_gate.pipeline import run_batch
from visual_quality_gate.task_pack import load_task_pack


class Provider:
    def review(self, task_pack: object, case: object, image_path: Path) -> dict[str, object]:
        case_id = getattr(case, "case_id")
        if case_id == "demo-cal-01":
            raise ProviderReviewError("temporary failure", {"case_id": case_id, "attempt": 2})
        return {
            "case_id": case_id,
            "processing_status": "completed",
            "verdict": "ship",
            "summary": "Clear and usable.",
            "issues": [],
            "unverifiable_checks": [],
            "blocking_reason": None,
        }


def test_provider_failure_does_not_discard_following_case(task_pack: Path) -> None:
    reviews = run_batch(load_task_pack(task_pack), Provider())

    assert [review.processing_status for review in reviews] == [ProcessingStatus.PROVIDER_ERROR, ProcessingStatus.COMPLETED]


class InvalidProvider:
    def review(self, task_pack: object, case: object, image_path: Path) -> dict[str, object]:
        return {
            "case_id": getattr(case, "case_id"),
            "processing_status": "completed",
            "verdict": "ship",
            "summary": "Invalid because it has a major issue.",
            "issues": [{"severity": "major", "observation": "Mismatch", "source_ids": ["STYLE-01"], "why_it_matters": "Guide", "suggested_fix": "Fix"}],
            "unverifiable_checks": [],
            "blocking_reason": None,
            "operational_metadata": {"status": "completed", "attempts": [{"status": "completed"}]},
        }


def test_invalid_review_keeps_attempt_metadata(task_pack: Path) -> None:
    review = run_batch(load_task_pack(task_pack), InvalidProvider())[0]

    assert review.operational_metadata == {"status": "invalid_review", "attempts": [{"status": "invalid_review"}]}
