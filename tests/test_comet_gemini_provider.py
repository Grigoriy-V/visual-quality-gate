from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

from visual_quality_gate.provider import ProviderReviewError
from visual_quality_gate.comet_gemini_provider import (
    CometGeminiConfig,
    CometGeminiProvider,
    build_request,
    to_gemini_response_schema,
)
from visual_quality_gate.task_pack import load_task_pack, select_cases


def test_request_keeps_task_pack_schema_and_image_input(task_pack: Path) -> None:
    pack = load_task_pack(task_pack)
    case = select_cases(pack, case_id="demo-cal-01").cases[0]
    request = build_request(pack, case, case.image_path, CometGeminiConfig(api_key="test-key"))

    assert request["generationConfig"]["responseMimeType"] == "application/json"
    assert request["generationConfig"]["temperature"] == 0.0
    assert request["generationConfig"]["maxOutputTokens"] == 4096
    remote_schema = request["generationConfig"]["responseSchema"]
    assert remote_schema == to_gemini_response_schema(json.loads((task_pack / "review.schema.json").read_text()))
    assert remote_schema["type"] == "OBJECT"
    assert remote_schema["properties"]["processing_status"] == {"type": "STRING", "enum": ["completed"]}
    assert remote_schema["properties"]["verdict"]["type"] == "STRING"
    assert remote_schema["properties"]["blocking_reason"] == {"type": "STRING", "nullable": True}
    assert "$schema" not in remote_schema
    parts = request["contents"][0]["parts"]
    assert parts[0]["inlineData"]["mimeType"] == "image/png"
    assert base64.b64decode(parts[0]["inlineData"]["data"]) == b"demo"
    assert "Case ID: demo-cal-01" in parts[1]["text"]


def test_provider_writes_raw_response_and_normalized_attempt(task_pack: Path, tmp_path: Path) -> None:
    pack = load_task_pack(task_pack)
    case = select_cases(pack, case_id="demo-cal-01").cases[0]
    seen: dict[str, Any] = {}

    def transport(url: str, headers: object, body: object, timeout: float) -> dict[str, object]:
        seen.update(url=url, headers=headers, body=body, timeout=timeout)
        return {
            "candidates": [{"content": {"parts": [{"text": json.dumps(_review(case.case_id))}]}}],
            "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 10, "thoughtsTokenCount": 5, "totalTokenCount": 115},
        }

    provider = CometGeminiProvider(CometGeminiConfig(api_key="test-key"), tmp_path, transport)
    review = provider.review(pack, case, case.image_path)

    assert seen["url"] == "https://api.cometapi.com/v1beta/models/gemini-3.1-flash-lite-preview:generateContent"
    assert seen["headers"] == {"Content-Type": "application/json", "x-goog-api-key": "test-key"}
    assert review["verdict"] == "ship"
    assert review["operational_metadata"]["prompt_tokens"] == 100
    assert review["operational_metadata"]["thinking_tokens"] == 5
    assert json.loads((tmp_path / "raw_responses.jsonl").read_text())["usageMetadata"]["totalTokenCount"] == 115
    attempt = json.loads((tmp_path / "attempts.jsonl").read_text())
    assert attempt["provider"] == "cometapi-gemini"
    assert attempt["cost_usd"] == 0.000038


def test_provider_preserves_exact_http_error_body(task_pack: Path, tmp_path: Path) -> None:
    pack = load_task_pack(task_pack)
    case = select_cases(pack, case_id="demo-cal-01").cases[0]

    def transport(*_: object) -> object:
        raise ProviderReviewError(
            "CometAPI returned an HTTP error.",
            {"http_status": 400, "retryable": False, "raw_response": {"error": {"message": "schema failed"}}},
        )

    provider = CometGeminiProvider(CometGeminiConfig(api_key="test-key"), tmp_path, transport)
    try:
        provider.review(pack, case, case.image_path)
    except ProviderReviewError:
        pass
    else:
        raise AssertionError("Expected provider error")

    assert json.loads((tmp_path / "raw_responses.jsonl").read_text()) == {"error": {"message": "schema failed"}}


def _review(case_id: str) -> dict[str, object]:
    return {
        "case_id": case_id,
        "processing_status": "completed",
        "verdict": "ship",
        "summary": "Clear and usable.",
        "issues": [],
        "unverifiable_checks": [],
        "blocking_reason": None,
    }
