import json
from pathlib import Path

from visual_quality_gate.artifacts import append_attempt_metrics, append_raw_response
from visual_quality_gate.evaluation import build_evaluation, build_final_evaluation, compare_calibration, compare_candidates


def test_journals_and_evaluation_are_local_and_deterministic(tmp_path: Path) -> None:
    raw_path = tmp_path / "raw_responses.jsonl"
    metrics_path = tmp_path / "attempts.jsonl"
    append_raw_response({"provider_result": {"text": "demo"}}, raw_path)
    append_attempt_metrics([{"case_id": "demo-cal-01", "attempt": 1, "cost_usd": 0.01, "secret": "excluded"}], metrics_path)
    assert json.loads(metrics_path.read_text(encoding="utf-8"))["cost_usd"] == 0.01
    assert "secret" not in metrics_path.read_text(encoding="utf-8")

    reviews = tmp_path / "reviews.jsonl"
    labels = tmp_path / "labels.jsonl"
    reviews.write_text(json.dumps({"case_id": "demo-cal-01", "processing_status": "completed", "verdict": "ship", "operational_metadata": {"cost_usd": 0.01}}) + "\n", encoding="utf-8")
    labels.write_text(json.dumps({"case_id": "demo-cal-01", "primary_verdict": "ship", "acceptable_verdicts": ["ship"], "serious_issues": []}) + "\n", encoding="utf-8")

    evaluation = build_evaluation(reviews, labels)
    assert evaluation["metrics"]["acceptable_matches"] == 1
    assert evaluation["protocol"]["provider_calls"] == 0

    comparison = compare_calibration(reviews, labels, "baseline_1")
    assert comparison["comparison_id"] == "baseline_1"
    assert compare_candidates(reviews, reviews, labels)["decision"] == "rejected"


def test_final_evaluation_requires_exact_split_coverage(task_pack: Path, tmp_path: Path) -> None:
    calibration_reviews = tmp_path / "calibration.jsonl"
    review_reviews = tmp_path / "review.jsonl"
    labels = tmp_path / "labels.jsonl"
    calibration_reviews.write_text(
        json.dumps(
            {
                "case_id": "demo-cal-01",
                "processing_status": "completed",
                "verdict": "ship",
                "operational_metadata": {
                    "attempts": [
                        {
                            "cost_usd": 0.01,
                            "runtime_seconds": 1.0,
                            "prompt_tokens": 10,
                            "completion_tokens": 2,
                            "total_tokens": 12,
                            "thinking_tokens": 1,
                        }
                    ]
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    review_reviews.write_text(
        json.dumps(
            {
                "case_id": "demo-review-01",
                "processing_status": "completed",
                "verdict": "reject",
                "operational_metadata": {"attempts": [{"cost_usd": 0.02, "runtime_seconds": 2.0}]},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    labels.write_text(
        json.dumps(
            {
                "case_id": "demo-cal-01",
                "primary_verdict": "ship",
                "acceptable_verdicts": ["ship"],
                "serious_issues": [],
            }
        )
        + "\n",
        encoding="utf-8",
    )

    from visual_quality_gate.task_pack import load_task_pack

    evaluation = build_final_evaluation(
        load_task_pack(task_pack), calibration_reviews, review_reviews, labels, "candidate_v1"
    )

    assert evaluation["protocol"]["provider_calls"] == 0
    assert evaluation["coverage"]["total_case_count"] == 2
    assert evaluation["calibration_metrics"]["acceptable_matches"] == 1
    assert evaluation["full_batch_metrics"]["verdict_counts"] == {"reject": 1, "ship": 1}
    assert evaluation["full_batch_metrics"]["call_count"] == 2
    assert evaluation["full_batch_metrics"]["total_cost_usd"] == 0.03
