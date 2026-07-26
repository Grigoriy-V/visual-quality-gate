from pathlib import Path

from visual_quality_gate.task_pack import load_task_pack, select_cases
from visual_quality_gate.validation import load_schema


ROOT = Path(__file__).parents[1]
PACK = ROOT / "demo-task-pack"


def test_demo_pack_has_new_dynamic_case_coverage() -> None:
    task_pack = load_task_pack(PACK)

    assert len(task_pack.cases) == 12
    assert len(select_cases(task_pack, split="calibration").cases) == 6
    assert len(select_cases(task_pack, split="review").cases) == 6
    assert task_pack.rule_ids == {
        "STYLE-01", "COLOR-01", "CHAR-01", "PROP-01", "COMP-01", "READABILITY-01", "INTEGRITY-01", "BRIEF-01"
    }
    assert load_schema(PACK / "review.schema.json")["title"] == "Visual quality-gate review"
