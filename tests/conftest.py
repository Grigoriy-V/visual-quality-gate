from __future__ import annotations

import json
from pathlib import Path

import pytest


@pytest.fixture
def review_schema() -> dict[str, object]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "required": [
            "case_id",
            "processing_status",
            "verdict",
            "summary",
            "issues",
            "unverifiable_checks",
            "blocking_reason",
        ],
        "properties": {
            "case_id": {"type": "string"},
            "processing_status": {"const": "completed"},
            "verdict": {"enum": ["ship", "reject", "human_review", "unsupported"]},
            "summary": {"type": "string"},
            "issues": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["severity", "observation", "source_ids", "why_it_matters", "suggested_fix"],
                    "properties": {
                        "severity": {"enum": ["critical", "major", "minor"]},
                        "observation": {"type": "string"},
                        "source_ids": {"type": "array", "items": {"type": "string"}},
                        "why_it_matters": {"type": "string"},
                        "suggested_fix": {"type": "string"},
                    },
                },
            },
            "unverifiable_checks": {
                "type": "array",
                "items": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["check_id", "reason", "blocking"],
                    "properties": {
                        "check_id": {"type": "string"},
                        "reason": {"type": "string"},
                        "blocking": {"type": "boolean"},
                    },
                },
            },
            "blocking_reason": {"type": ["string", "null"]},
            "operational_metadata": {"type": "object"},
        },
    }


@pytest.fixture
def task_pack(tmp_path: Path, review_schema: dict[str, object]) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "case-a.png").write_bytes(b"demo")
    (tmp_path / "assets" / "case-b.png").write_bytes(b"demo")
    (tmp_path / "guide.md").write_text("# Demo guide\n\n## STYLE-01\nUse clear shapes.\n", encoding="utf-8")
    cases = [
        {"case_id": "demo-cal-01", "split": "calibration", "image_path": "assets/case-a.png", "brief": "A clear scene."},
        {"case_id": "demo-review-01", "split": "review", "image_path": "assets/case-b.png", "brief": "Another clear scene."},
    ]
    (tmp_path / "cases.jsonl").write_text("".join(json.dumps(case) + "\n" for case in cases), encoding="utf-8")
    (tmp_path / "review.schema.json").write_text(json.dumps(review_schema), encoding="utf-8")
    return tmp_path
