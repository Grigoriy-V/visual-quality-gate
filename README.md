# Visual Quality Gate

A compact, runnable case study for reviewing illustrations against a written
visual guide. The project is deliberately small: a Python CLI, a fictional demo
task pack, frozen provider outputs, and offline evaluation. It is not a UI,
service, image-generation workflow, or production moderation system.

## Problem

Generated illustrations can look coherent at a glance while still failing a
style guide or brief through a local defect: a broken prop connection, an
unapproved palette role, an ambiguous action, or a malformed contour. The goal
is to make those checks structured, repeatable, and auditable without turning
them into a large platform.

## What is included

- A provider-neutral Python core with independent case processing, local JSON
  Schema and semantic validation, safe verdicts, error isolation, one bounded
  transient retry, and append-only attempt/raw-response journals.
- A fictional **Signal Garden** task pack: guide, JSON Schema, six labelled
  calibration images, and six unlabelled review images.
- A thin CometAPI Gemini-native adapter. Provider request, response, error,
  usage, and cost translation are isolated there.
- Frozen calibration and review artifacts plus a fully offline final
  evaluation.

## Architecture

```text
task pack (guide + brief + image)
              |
              v
provider adapter -> structured response -> local validation -> review JSONL
                                                              |
                                                              v
             evaluator-only calibration labels -> offline comparison/final evaluation
```

The guide and brief are model inputs. Calibration labels and evaluator comments
are not model inputs. Raw provider responses are preserved for auditability;
the reviewer never receives evaluator labels or feedback.

## Frozen result

`improved_v1` is the selected demo candidate. Its calibration evaluation and
full-batch summary are generated entirely from frozen local artifacts.

| Measure | Result |
| --- | ---: |
| Calibration primary / acceptable matches | 6 / 6 |
| Unsafe ships | 0 |
| Full batch completed | 12 / 12 |
| Full-batch verdicts | 8 ship, 4 reject |
| Full-batch cost | $0.0259532 |
| Full-batch runtime | 156.63 s |

See [the final evaluation](runs/improved_v1/final_evaluation.json) and the
[calibration comparison](runs/improved_v1/improved_v1_comparison.json).

## Calibration evidence

The six calibration images make the labelled decision boundary visible. These
are evaluator-only labels: `cal-05` accepts either `ship` or `human_review`.

<table>
  <tr>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-01.png" width="220" alt="cal-01: ship"><br><strong>cal-01</strong><br>ship</td>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-02.png" width="220" alt="cal-02: ship"><br><strong>cal-02</strong><br>ship</td>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-03.png" width="220" alt="cal-03: reject for broken bicycle or parking-arch geometry"><br><strong>cal-03</strong><br>reject · geometry</td>
  </tr>
  <tr>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-04.png" width="220" alt="cal-04: reject for pants outside the palette"><br><strong>cal-04</strong><br>reject · palette</td>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-05.png" width="220" alt="cal-05: ship or human review"><br><strong>cal-05</strong><br>ship / human review</td>
    <td align="center"><img src="demo-task-pack/assets/calibration/cal-06.png" width="220" alt="cal-06: ship"><br><strong>cal-06</strong><br>ship</td>
  </tr>
</table>

## Review evidence

The frozen review pack remains unlabelled. The recorded model verdicts below
are examples for inspection, not an automatic quality benchmark.

<table>
  <tr>
    <td align="center"><img src="demo-task-pack/assets/review/rev_01.png" width="220" alt="review case 01: reject"><br><strong>rev-01</strong><br>model: reject</td>
    <td align="center"><img src="demo-task-pack/assets/review/rev_02.png" width="220" alt="review case 02: reject"><br><strong>rev-02</strong><br>model: reject</td>
    <td align="center"><img src="demo-task-pack/assets/review/rev_03.png" width="220" alt="review case 03: ship"><br><strong>rev-03</strong><br>model: ship</td>
  </tr>
  <tr>
    <td align="center"><img src="demo-task-pack/assets/review/rev_04.png" width="220" alt="review case 04: ship"><br><strong>rev-04</strong><br>model: ship</td>
    <td align="center"><img src="demo-task-pack/assets/review/rev_05.png" width="220" alt="review case 05: ship"><br><strong>rev-05</strong><br>model: ship</td>
    <td align="center"><img src="demo-task-pack/assets/review/rev_06.png" width="220" alt="review case 06: ship"><br><strong>rev-06</strong><br>model: ship</td>
  </tr>
</table>

## Quality and cost trade-off

The adapter requests structured JSON and records each attempt's runtime, token
usage, and normalized cost. The current CLI defaults to temperature `0.0`, a
180-second transport timeout, and a 4,096-token output ceiling. The ceiling is
a safety and cost control: a truncated or invalid structured response is a
failed review, never a silent approval.

The review pack is intentionally not assigned post-hoc quality labels. The
final evaluation therefore scores calibration verdict agreement and reports
review-run operations, rather than claiming an automatic quality score for all
12 cases.

## Reproduce locally

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync --locked
uv run --locked python -m pytest
```

Rebuild the frozen final evaluation without a provider key or network call:

```bash
uv run --locked visual-quality-gate final-evaluation --task-pack demo-task-pack --calibration-reviews runs/improved_v1/reviews.jsonl --review-reviews runs/improved_v1_review_v2/reviews.jsonl --labels demo-task-pack/calibration_labels.jsonl --candidate-id improved_v1 --output runs/improved_v1/final_evaluation.json
```

A live review is an external, potentially paid call and requires
`COMETAPI_KEY` in the environment. It is deliberately not part of the default
verification path:

```bash
uv run --locked visual-quality-gate review-comet-gemini --task-pack demo-task-pack --split calibration --run-id example_calibration --run-dir runs/example_calibration
```

## Evidence and limitations

The intended four-directory research journal is documented in
[runs/README.md](runs/README.md). They are a compact record of selected
iterations, not a claim that every historical attempt was selected.

This case evaluates visible guide and brief compliance only. It cannot infer
licensing, ownership, consent, production approval, or author intent. Review
issue text remains subject to human inspection, and a historic review run must
be paired with the same frozen task-pack snapshot before it is treated as a
fully reproducible public example.

For the narrative version, read [the case study](docs/case_study.md).

## License

[MIT](LICENSE)
