"""Offline command-line entry points for the neutral core."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .comet_gemini_provider import (
    CometGeminiConfig,
    CometGeminiProvider,
    DEFAULT_MAX_OUTPUT_TOKENS,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT_SECONDS,
)
from .evaluation import build_evaluation, build_final_evaluation, compare_calibration, write_evaluation
from .pipeline import run_batch, write_reviews
from .run_manifest import build_manifest, build_run_config_snapshot, write_manifest, write_run_config_snapshot
from .task_pack import load_task_pack, select_cases


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="visual-quality-gate")
    commands = parser.add_subparsers(dest="command", required=True)
    evaluate = commands.add_parser("evaluate", help="Build evaluation from frozen reviews and labels.")
    evaluate.add_argument("--reviews", type=Path, required=True)
    evaluate.add_argument("--labels", type=Path, required=True)
    evaluate.add_argument("--output", type=Path, required=True)
    compare = commands.add_parser("compare-calibration", help="Compare frozen calibration reviews with evaluator-only labels.")
    compare.add_argument("--reviews", type=Path, required=True)
    compare.add_argument("--labels", type=Path, required=True)
    compare.add_argument("--comparison-id", required=True)
    compare.add_argument("--output", type=Path, required=True)
    final_evaluation = commands.add_parser("final-evaluation", help="Build an offline summary for frozen calibration and review runs.")
    final_evaluation.add_argument("--task-pack", type=Path, required=True)
    final_evaluation.add_argument("--calibration-reviews", type=Path, required=True)
    final_evaluation.add_argument("--review-reviews", type=Path, required=True)
    final_evaluation.add_argument("--labels", type=Path, required=True)
    final_evaluation.add_argument("--candidate-id", required=True)
    final_evaluation.add_argument("--output", type=Path, required=True)
    manifest = commands.add_parser("build-manifest", help="Build a manifest from frozen run artifacts.")
    manifest.add_argument("--run-id", required=True)
    manifest.add_argument("--run-dir", type=Path, required=True)
    review = commands.add_parser("review-comet-gemini", help="Run a human-approved CometAPI Gemini review batch.")
    review.add_argument("--task-pack", type=Path, required=True)
    review.add_argument("--run-dir", type=Path, required=True)
    review.add_argument("--run-id", required=True)
    review.add_argument("--split", choices=["calibration", "review"])
    review.add_argument("--case-id")
    review.add_argument("--model", default=DEFAULT_MODEL)
    review.add_argument("--thinking-level", choices=["MINIMAL", "LOW", "MEDIUM", "HIGH"], default="LOW")
    review.add_argument("--timeout-seconds", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    review.add_argument("--max-output-tokens", type=int, default=DEFAULT_MAX_OUTPUT_TOKENS)
    args = parser.parse_args(argv)
    if args.command == "evaluate":
        write_evaluation(build_evaluation(args.reviews, args.labels), args.output)
        return 0
    if args.command == "compare-calibration":
        write_evaluation(compare_calibration(args.reviews, args.labels, args.comparison_id), args.output)
        return 0
    if args.command == "final-evaluation":
        write_evaluation(
            build_final_evaluation(
                load_task_pack(args.task_pack),
                args.calibration_reviews,
                args.review_reviews,
                args.labels,
                args.candidate_id,
            ),
            args.output,
        )
        return 0
    if args.command == "build-manifest":
        write_manifest(build_manifest(args.run_id, args.run_dir), args.run_dir / "run_manifest.json")
        return 0
    if args.command == "review-comet-gemini":
        task_pack = load_task_pack(args.task_pack)
        selected = select_cases(task_pack, split=args.split, case_id=args.case_id)
        config = CometGeminiConfig.from_environment(
            model=args.model,
            thinking_level=args.thinking_level,
            timeout_seconds=args.timeout_seconds,
            max_output_tokens=args.max_output_tokens,
        )
        schema = json.loads((selected.root / "review.schema.json").read_text(encoding="utf-8"))
        write_run_config_snapshot(
            build_run_config_snapshot(
                provider="cometapi-gemini",
                model=config.model,
                settings={
                    "endpoint_format": "gemini_native_generate_content",
                    "temperature": config.temperature,
                    "thinking_level": config.thinking_level,
                    "timeout_seconds": config.timeout_seconds,
                    "max_output_tokens": config.max_output_tokens,
                    "input_usd_per_million": config.input_usd_per_million,
                    "output_usd_per_million": config.output_usd_per_million,
                },
                guide=selected.guide,
                review_schema=schema,
            ),
            args.run_dir,
        )
        write_reviews(run_batch(selected, CometGeminiProvider(config, args.run_dir)), args.run_dir / "reviews.jsonl")
        write_manifest(build_manifest(args.run_id, args.run_dir), args.run_dir / "run_manifest.json")
        return 0
    return 2
