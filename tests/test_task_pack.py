from pathlib import Path

from visual_quality_gate.task_pack import load_task_pack, select_cases


def test_loads_dynamic_cases_and_generic_rule_ids(task_pack: Path) -> None:
    loaded = load_task_pack(task_pack)

    assert loaded.rule_ids == {"STYLE-01"}
    assert [case.case_id for case in select_cases(loaded, split="calibration").cases] == ["demo-cal-01"]
    assert loaded.allowed_source_ids(loaded.cases[0]) == {"STYLE-01", "brief:demo-cal-01"}
