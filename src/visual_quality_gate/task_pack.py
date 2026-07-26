"""Load a self-contained task pack without fixed IDs or guide boundaries."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path


SPLITS = frozenset({"calibration", "review"})


@dataclass(frozen=True)
class Case:
    case_id: str
    split: str
    image_path: Path
    brief: str


@dataclass(frozen=True)
class TaskPack:
    root: Path
    guide: str
    rule_ids: frozenset[str]
    cases: tuple[Case, ...]

    def allowed_source_ids(self, case: Case) -> frozenset[str]:
        return frozenset({*self.rule_ids, f"brief:{case.case_id}"})


def load_task_pack(root: Path) -> TaskPack:
    root = root.resolve()
    guide = (root / "guide.md").read_text(encoding="utf-8")
    rule_ids = frozenset(re.findall(r"^##\s+([A-Z][A-Z0-9_]*-\d+)\b", guide, flags=re.MULTILINE))
    if not rule_ids:
        raise ValueError("Guide must contain at least one rule heading such as RULE-01")
    cases = tuple(_load_cases(root / "cases.jsonl", root))
    if not cases:
        raise ValueError("Task pack contains no cases")
    case_ids = [case.case_id for case in cases]
    if len(case_ids) != len(set(case_ids)):
        raise ValueError("Task pack contains duplicate case_id values")
    return TaskPack(root=root, guide=guide, rule_ids=rule_ids, cases=cases)


def select_cases(task_pack: TaskPack, *, split: str | None = None, case_id: str | None = None) -> TaskPack:
    if split is not None and case_id is not None:
        raise ValueError("split and case_id selectors are mutually exclusive")
    if split is not None:
        if split not in SPLITS:
            raise ValueError(f"Unknown split: {split}")
        cases = tuple(case for case in task_pack.cases if case.split == split)
    elif case_id is not None:
        cases = tuple(case for case in task_pack.cases if case.case_id == case_id)
        if not cases:
            raise ValueError(f"Unknown case_id: {case_id}")
    else:
        cases = task_pack.cases
    return TaskPack(task_pack.root, task_pack.guide, task_pack.rule_ids, cases)


def _load_cases(path: Path, root: Path) -> list[Case]:
    cases: list[Case] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
            case_id, split, brief = raw["case_id"], raw["split"], raw["brief"]
            image_path = (root / Path(raw["image_path"])).resolve()
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ValueError(f"Invalid case at {path}:{line_number}") from error
        if not all(isinstance(value, str) and value for value in (case_id, split, brief)) or split not in SPLITS:
            raise ValueError(f"Invalid case fields at {path}:{line_number}")
        if root not in image_path.parents:
            raise ValueError(f"Case image path escapes task pack at {path}:{line_number}")
        cases.append(Case(case_id, split, image_path, brief))
    return cases
