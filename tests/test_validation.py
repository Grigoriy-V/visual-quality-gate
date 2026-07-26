import pytest

from visual_quality_gate.validation import ReviewValidationError, validate_review


def _review() -> dict[str, object]:
    return {
        "case_id": "demo-cal-01",
        "processing_status": "completed",
        "verdict": "ship",
        "summary": "Clear and usable.",
        "issues": [],
        "unverifiable_checks": [],
        "blocking_reason": None,
    }


def test_serious_issue_cannot_ship(review_schema: dict[str, object]) -> None:
    review = _review()
    review["issues"] = [
        {
            "severity": "major",
            "observation": "A serious mismatch.",
            "source_ids": ["STYLE-01"],
            "why_it_matters": "It weakens the guide.",
            "suggested_fix": "Correct the mismatch.",
        }
    ]

    with pytest.raises(ReviewValidationError, match="serious issue"):
        validate_review(review, expected_case_id="demo-cal-01", allowed_source_ids=frozenset({"STYLE-01"}), schema=review_schema)
