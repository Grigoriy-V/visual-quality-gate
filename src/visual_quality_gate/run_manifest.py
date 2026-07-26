"""Configuration snapshots and manifests for frozen provider runs."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ARTIFACT_FILENAMES = ("reviews.jsonl", "raw_responses.jsonl", "attempts.jsonl")
RUN_CONFIG_FILENAME = "run_config.json"


def build_run_config_snapshot(
    *,
    provider: str,
    model: str,
    settings: Mapping[str, Any],
    guide: str,
    review_schema: Mapping[str, Any],
) -> dict[str, Any]:
    if not provider or not model:
        raise ValueError("provider and model are required")
    config = {
        "provider": provider,
        "model": model,
        "settings": dict(settings),
        "hashes": {
            "guide_sha256": _hash(guide),
            "review_schema_sha256": _hash_json(review_schema),
        },
    }
    config["hashes"]["config_sha256"] = _hash_json(config)
    return {"snapshot_version": 1, "provenance": "captured_at_run_start", **config}


def write_run_config_snapshot(snapshot: Mapping[str, Any], run_dir: Path) -> Path:
    path = run_dir / RUN_CONFIG_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(snapshot), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def build_manifest(run_id: str, run_dir: Path) -> dict[str, Any]:
    if not run_id or any(character not in "abcdefghijklmnopqrstuvwxyz0123456789_-" for character in run_id):
        raise ValueError("run_id must use lowercase letters, digits, underscores, or hyphens")
    missing = [name for name in ARTIFACT_FILENAMES if not (run_dir / name).is_file()]
    if missing:
        raise ValueError("Required run artifacts are missing: " + ", ".join(missing))
    snapshot = _load_snapshot(run_dir / RUN_CONFIG_FILENAME)
    attempts = _load_jsonl(run_dir / "attempts.jsonl")
    providers = {record.get("provider") for record in attempts if isinstance(record.get("provider"), str)}
    models = {record.get("model") for record in attempts if isinstance(record.get("model"), str)}
    if providers != {snapshot["provider"]} or models != {snapshot["model"]}:
        raise ValueError("Attempt metrics do not match the captured configuration")
    case_ids = {record.get("case_id") for record in attempts if isinstance(record.get("case_id"), str)}
    if not case_ids:
        raise ValueError("Attempt metrics must contain at least one case_id")
    return {
        "manifest_version": 1,
        "run_id": run_id,
        "provenance": snapshot["provenance"],
        "provider": snapshot["provider"],
        "model": snapshot["model"],
        "settings": snapshot["settings"],
        "hashes": snapshot["hashes"],
        "config_snapshot": RUN_CONFIG_FILENAME,
        "artifacts": [*ARTIFACT_FILENAMES, RUN_CONFIG_FILENAME],
        "selection": {
            "case_count": len(case_ids),
            "call_count": len(attempts),
            "retry_count": len(attempts) - len(case_ids),
        },
    }


def write_manifest(manifest: Mapping[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(dict(manifest), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _load_snapshot(path: Path) -> dict[str, Any]:
    try:
        snapshot = json.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise ValueError("Run configuration snapshot is missing") from error
    required = {"snapshot_version", "provenance", "provider", "model", "settings", "hashes"}
    if not isinstance(snapshot, dict) or set(snapshot) != required:
        raise ValueError("Invalid run configuration snapshot")
    if snapshot["snapshot_version"] != 1 or snapshot["provenance"] != "captured_at_run_start":
        raise ValueError("Invalid run configuration snapshot")
    if not isinstance(snapshot["provider"], str) or not isinstance(snapshot["model"], str):
        raise ValueError("Invalid run configuration snapshot")
    if not isinstance(snapshot["settings"], dict) or not isinstance(snapshot["hashes"], dict):
        raise ValueError("Invalid run configuration snapshot")
    expected = {"guide_sha256", "review_schema_sha256", "config_sha256"}
    if set(snapshot["hashes"]) != expected:
        raise ValueError("Invalid run configuration snapshot")
    config = {
        "provider": snapshot["provider"],
        "model": snapshot["model"],
        "settings": snapshot["settings"],
        "hashes": {
            "guide_sha256": snapshot["hashes"]["guide_sha256"],
            "review_schema_sha256": snapshot["hashes"]["review_schema_sha256"],
        },
    }
    if snapshot["hashes"]["config_sha256"] != _hash_json(config):
        raise ValueError("Invalid run configuration snapshot")
    return snapshot


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("Run metrics must contain only objects")
            records.append(record)
    return records


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _hash_json(value: Any) -> str:
    return _hash(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False))
