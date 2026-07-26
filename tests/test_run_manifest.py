import json
from pathlib import Path

from visual_quality_gate.run_manifest import (
    build_manifest,
    build_run_config_snapshot,
    write_run_config_snapshot,
)


def test_manifest_uses_captured_neutral_configuration(tmp_path: Path) -> None:
    snapshot = build_run_config_snapshot(
        provider="example-provider",
        model="example-model",
        settings={"temperature": 0},
        guide="# Guide\n\n## STYLE-01\n",
        review_schema={"type": "object"},
    )
    write_run_config_snapshot(snapshot, tmp_path)
    (tmp_path / "reviews.jsonl").write_text("{}\n", encoding="utf-8")
    (tmp_path / "raw_responses.jsonl").write_text("{}\n", encoding="utf-8")
    (tmp_path / "attempts.jsonl").write_text(
        json.dumps({"case_id": "demo-cal-01", "attempt": 1, "provider": "example-provider", "model": "example-model"}) + "\n",
        encoding="utf-8",
    )

    manifest = build_manifest("baseline_1", tmp_path)

    assert manifest["selection"] == {"case_count": 1, "call_count": 1, "retry_count": 0}
    assert manifest["provider"] == "example-provider"
