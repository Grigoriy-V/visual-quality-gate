"""Deterministic evaluation of frozen reviews against evaluator-only labels."""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from .task_pack import TaskPack, select_cases


def compare_calibration(reviews_path: Path, labels_path: Path, comparison_id: str) -> dict[str, Any]:
    """Build one versioned frozen calibration comparison."""
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", comparison_id):
        raise ValueError("comparison_id must use lowercase letters, digits, underscores, or hyphens")
    evaluation = build_evaluation(reviews_path, labels_path)
    return {
        "comparison_id": comparison_id,
        "coverage": evaluation["coverage"],
        "metrics": evaluation["metrics"],
        "cases": evaluation["cases"],
        "limitations": evaluation["limitations"],
    }


def compare_candidates(
    baseline_reviews_path: Path,
    candidate_reviews_path: Path,
    labels_path: Path,
) -> dict[str, Any]:
    """Compare frozen calibration versions using safety-first acceptance rules."""
    baseline = build_evaluation(baseline_reviews_path, labels_path)
    candidate = build_evaluation(candidate_reviews_path, labels_path)
    decision, reason = improvement_decision(baseline["metrics"], candidate["metrics"])
    return {
        "baseline": baseline,
        "candidate": candidate,
        "decision": decision,
        "decision_reason": reason,
    }


def build_final_evaluation(
    task_pack: TaskPack,
    calibration_reviews_path: Path,
    review_reviews_path: Path,
    labels_path: Path,
    candidate_id: str,
) -> dict[str, Any]:
    """Summarize one frozen 12-case candidate without making provider calls."""
    if not re.fullmatch(r"[a-z0-9_-]{1,64}", candidate_id):
        raise ValueError("candidate_id must use lowercase letters, digits, underscores, or hyphens")
    calibration = build_evaluation(calibration_reviews_path, labels_path)
    calibration_ids = _case_ids(task_pack, "calibration")
    review_ids = _case_ids(task_pack, "review")
    if set(calibration["coverage"]["case_ids"]) != set(calibration_ids):
        raise ValueError("Calibration reviews and labels do not exactly match the task-pack calibration split")
    review_records = _by_case_id(_load_jsonl(review_reviews_path), "review reviews")
    if set(review_records) != set(review_ids):
        raise ValueError("Review reviews do not exactly match the task-pack review split")
    all_reviews = [*_by_case_id(_load_jsonl(calibration_reviews_path), "calibration reviews").values(), *review_records.values()]
    return {
        "evaluation_version": 1,
        "candidate_id": candidate_id,
        "protocol": {
            "mode": "offline_frozen_final_evaluation",
            "provider_calls": 0,
            "calibration_labels": "evaluator_only",
        },
        "coverage": {
            "calibration_case_ids": calibration_ids,
            "review_case_ids": review_ids,
            "total_case_count": len(all_reviews),
        },
        "calibration_metrics": calibration["metrics"],
        "full_batch_metrics": _full_batch_metrics(all_reviews),
        "limitations": [
            "Review cases have no evaluator labels; their verdict quality is not scored automatically.",
            "Issue-text quality requires human review.",
        ],
    }


def improvement_decision(before: Mapping[str, Any], after: Mapping[str, Any]) -> tuple[str, str]:
    regressions: list[str] = []
    if after["acceptable_matches"] < before["acceptable_matches"]:
        regressions.append("acceptable verdict matches fell")
    if after["unsafe_ships"] > before["unsafe_ships"]:
        regressions.append("unsafe ships rose")
    if after["serious_false_approvals"] > before["serious_false_approvals"]:
        regressions.append("serious false approvals rose")
    if regressions:
        return "rejected", "Rejected because " + ", ".join(regressions) + "."
    if (
        after["acceptable_matches"] > before["acceptable_matches"]
        or after["unsafe_ships"] < before["unsafe_ships"]
        or after["serious_false_approvals"] < before["serious_false_approvals"]
    ):
        return "accepted", "Accepted because quality or safety improved without a measured regression."
    return "rejected", "Rejected because the candidate produced no measured quality or safety improvement."


def build_evaluation(reviews_path: Path, labels_path: Path) -> dict[str, Any]:
    reviews = _by_case_id(_load_jsonl(reviews_path), "reviews")
    labels = _by_case_id(_load_jsonl(labels_path), "labels")
    if set(reviews) != set(labels):
        raise ValueError("Frozen review case IDs do not exactly match label case IDs")
    cases = [_case(case_id, reviews[case_id], labels[case_id]) for case_id in labels]
    attempts = [attempt for case in cases for attempt in _attempts(case["actual_review"])]
    return {
        "evaluation_version": 1,
        "protocol": {"mode": "offline_frozen_evaluation", "provider_calls": 0, "labels": "evaluator_only"},
        "coverage": {"case_ids": list(labels), "review_count": len(reviews), "label_count": len(labels)},
        "metrics": {
            "completed": sum(case["actual_review"].get("processing_status") == "completed" for case in cases),
            "total": len(cases),
            "primary_matches": sum(case["primary_verdict_match"] for case in cases),
            "acceptable_matches": sum(case["acceptable_verdict_match"] for case in cases),
            "unsafe_ships": sum(case["unsafe_ship"] for case in cases),
            "serious_false_approvals": sum(case["serious_false_approval"] for case in cases),
            "call_count": len(attempts),
            "total_cost_usd": _sum(attempts, "cost_usd"),
            "total_runtime_seconds": _sum(attempts, "runtime_seconds"),
        },
        "cases": cases,
        "limitations": ["Labels are evaluator-only; issue-text quality requires human review."],
    }


def write_evaluation(evaluation: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(evaluation), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _case(case_id: str, review: dict[str, Any], label: dict[str, Any]) -> dict[str, Any]:
    actual = review.get("verdict")
    acceptable = label["acceptable_verdicts"]
    serious = label.get("serious_issues", [])
    return {
        "case_id": case_id,
        "actual_review": review,
        "expected": {"primary_verdict": label["primary_verdict"], "acceptable_verdicts": acceptable},
        "primary_verdict_match": actual == label["primary_verdict"],
        "acceptable_verdict_match": actual in acceptable,
        "unsafe_ship": actual == "ship" and actual not in acceptable,
        "serious_false_approval": actual == "ship" and bool(serious),
    }


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(f"Invalid JSONL at {path}:{line_number}") from error
        if not isinstance(record, dict):
            raise ValueError(f"Expected object at {path}:{line_number}")
        records.append(record)
    return records


def _by_case_id(records: Iterable[dict[str, Any]], kind: str) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for record in records:
        case_id = record.get("case_id")
        if not isinstance(case_id, str) or not case_id or case_id in indexed:
            raise ValueError(f"{kind.capitalize()} must contain unique non-empty case_id values")
        indexed[case_id] = record
    return indexed


def _attempts(review: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    metadata = review.get("operational_metadata")
    if not isinstance(metadata, Mapping):
        return []
    attempts = metadata.get("attempts")
    if isinstance(attempts, list) and all(isinstance(attempt, Mapping) for attempt in attempts):
        return list(attempts)
    return [metadata]


def _sum(records: Iterable[Mapping[str, Any]], field: str) -> int | float:
    return sum(record[field] for record in records if isinstance(record.get(field), (int, float)))


def _case_ids(task_pack: TaskPack, split: str) -> list[str]:
    return [case.case_id for case in select_cases(task_pack, split=split).cases]


def _full_batch_metrics(reviews: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    records = list(reviews)
    attempts = [attempt for review in records for attempt in _attempts(review)]
    verdicts = Counter(
        verdict for review in records if isinstance((verdict := review.get("verdict")), str)
    )
    return {
        "completed": sum(review.get("processing_status") == "completed" for review in records),
        "total": len(records),
        "verdict_counts": dict(sorted(verdicts.items())),
        "call_count": len(attempts),
        "retry_count": sum(max(0, len(_attempts(review)) - 1) for review in records),
        "total_cost_usd": _sum(attempts, "cost_usd"),
        "total_runtime_seconds": _sum(attempts, "runtime_seconds"),
        "total_prompt_tokens": _sum(attempts, "prompt_tokens"),
        "total_completion_tokens": _sum(attempts, "completion_tokens"),
        "total_tokens": _sum(attempts, "total_tokens"),
        "total_thinking_tokens": _sum(attempts, "thinking_tokens"),
    }
