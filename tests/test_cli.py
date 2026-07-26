from __future__ import annotations

import json
from pathlib import Path

from visual_quality_gate.cli import main


def test_compare_calibration_cli_writes_versioned_artifact(tmp_path: Path) -> None:
    reviews = tmp_path / "reviews.jsonl"
    labels = tmp_path / "labels.jsonl"
    output = tmp_path / "comparison.json"
    reviews.write_text(
        json.dumps(
            {
                "case_id": "cal-01",
                "processing_status": "completed",
                "verdict": "ship",
                "operational_metadata": {"attempts": [{"cost_usd": 0.01, "runtime_seconds": 1.0}]},
            }
        )
        + "\n",
        encoding="utf-8",
    )
    labels.write_text(
        json.dumps(
            {"case_id": "cal-01", "primary_verdict": "ship", "acceptable_verdicts": ["ship"], "serious_issues": []}
        )
        + "\n",
        encoding="utf-8",
    )

    assert main(["compare-calibration", "--reviews", str(reviews), "--labels", str(labels), "--comparison-id", "baseline_v0", "--output", str(output)]) == 0

    comparison = json.loads(output.read_text(encoding="utf-8"))
    assert comparison["comparison_id"] == "baseline_v0"
    assert comparison["metrics"]["acceptable_matches"] == 1
