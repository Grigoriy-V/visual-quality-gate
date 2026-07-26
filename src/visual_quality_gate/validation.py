"""JSON Schema and safety validation for provider output."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator


class ReviewValidationError(ValueError):
    """A provider review cannot safely enter the result set."""


def load_schema(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_review(
    review: Mapping[str, Any], *, expected_case_id: str, allowed_source_ids: frozenset[str], schema: Mapping[str, Any]
) -> None:
    errors = sorted(Draft202012Validator(schema).iter_errors(dict(review)), key=lambda error: list(error.path))
    if errors:
        raise ReviewValidationError(errors[0].message)
    if review["case_id"] != expected_case_id:
        raise ReviewValidationError("Review case_id does not match its input case")

    cited_ids = {source_id for issue in review["issues"] for source_id in issue["source_ids"]}
    unknown_ids = cited_ids - allowed_source_ids
    if unknown_ids:
        raise ReviewValidationError(f"Review cites unknown source IDs: {', '.join(sorted(unknown_ids))}")

    if review["verdict"] == "ship":
        if any(issue["severity"] in {"critical", "major"} for issue in review["issues"]):
            raise ReviewValidationError("A review with a serious issue cannot ship")
        if any(check.get("blocking", False) for check in review["unverifiable_checks"]):
            raise ReviewValidationError("A review with a blocking unverifiable check cannot ship")
        if review["blocking_reason"]:
            raise ReviewValidationError("A review with a blocking reason cannot ship")
