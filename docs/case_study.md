# Visual Quality Gate: a small evidence-led review case

## The problem

Illustration review is often reduced to a broad aesthetic judgement. That is
not enough when a release decision depends on a short guide and a concrete
brief. A scene may look polished while a bicycle frame is disconnected, a
restricted color is used in the wrong role, or the requested activity is not
actually readable.

This case builds a minimal visual quality gate for that decision. It turns one
guide, one brief, and one image into a structured review while retaining the
evidence needed to understand what happened later.

## The design

The implementation deliberately avoids product architecture. There is no UI,
database, service, Docker image, or image-generation subsystem. The runnable
core is a Python CLI with four responsibilities:

1. Load self-contained cases from a task pack without fixed asset references or guide
   section boundaries.
2. Send a guide, brief, and image through a thin provider adapter that requests
   structured JSON.
3. Validate the response locally with JSON Schema and semantic checks, keeping
   uncertain or failed processing separate from a `ship` verdict.
4. Preserve frozen reviews, raw provider responses, attempt journals, and
   offline evaluation artifacts.

Provider-specific translation stays in one adapter. The rest of the pipeline
does not depend on a particular model endpoint.

## Demo protocol

The public demo uses the fictional Signal Garden illustration style. It has six
calibration cases with evaluator-only labels and six review cases. Labels never
enter the review prompt. This allows calibration to measure verdict agreement
without turning evaluator comments into hidden instructions for the model.

The final evaluator is offline: it consumes frozen JSONL artifacts, validates
the exact calibration and review coverage, scores calibration agreement, and
reports operations for all twelve cases. It does not make provider calls.

## Result

The selected `improved_v1` candidate reached 6/6 primary and acceptable
calibration matches with no unsafe approvals. Its twelve-case frozen batch
completed in 156.63 seconds for $0.0259532, producing eight `ship` and four
`reject` verdicts.

## Calibration evidence

The labelled calibration pack makes the decision boundary visible. These are
evaluator-only labels; `cal-05` accepts either `ship` or `human_review`.

<table>
  <tr>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-01.png" width="220" alt="cal-01: ship"><br><strong>cal-01</strong><br>ship</td>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-02.png" width="220" alt="cal-02: ship"><br><strong>cal-02</strong><br>ship</td>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-03.png" width="220" alt="cal-03: reject for broken bicycle or parking-arch geometry"><br><strong>cal-03</strong><br>reject · geometry</td>
  </tr>
  <tr>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-04.png" width="220" alt="cal-04: reject for pants outside the palette"><br><strong>cal-04</strong><br>reject · palette</td>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-05.png" width="220" alt="cal-05: ship or human review"><br><strong>cal-05</strong><br>ship / human review</td>
    <td align="center"><img src="../demo-task-pack/assets/calibration/cal-06.png" width="220" alt="cal-06: ship"><br><strong>cal-06</strong><br>ship</td>
  </tr>
</table>

## Review evidence

The second half of the frozen batch is a set of unlabelled review cases. The
grid shows the recorded model verdicts; unlike calibration, these examples are
not presented as an automatic quality benchmark.

<table>
  <tr>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_01.png" width="220" alt="review case 01: reject"><br><strong>rev-01</strong><br>model: reject</td>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_02.png" width="220" alt="review case 02: reject"><br><strong>rev-02</strong><br>model: reject</td>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_03.png" width="220" alt="review case 03: ship"><br><strong>rev-03</strong><br>model: ship</td>
  </tr>
  <tr>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_04.png" width="220" alt="review case 04: ship"><br><strong>rev-04</strong><br>model: ship</td>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_05.png" width="220" alt="review case 05: ship"><br><strong>rev-05</strong><br>model: ship</td>
    <td align="center"><img src="../demo-task-pack/assets/review/rev_06.png" width="220" alt="review case 06: ship"><br><strong>rev-06</strong><br>model: ship</td>
  </tr>
</table>

The result is intentionally narrow. It shows that a small structured gate can
reliably separate the labelled positive and negative examples in this demo. It
does not establish general visual-evaluation accuracy, provider independence in
practice, or a production service-level guarantee.

## Cost and reliability choices

The adapter records per-attempt runtime, token usage, and cost. The current
defaults use temperature `0.0`, a 180-second transport timeout, and a
4,096-token output cap. The cap is important because long model reasoning can
be expensive even when the visible JSON is short. If the limit produces an
incomplete response, local validation fails safely rather than approving the
image.

Independent case processing means one failed provider response does not erase
the rest of the batch. Attempt and raw-response journals make a later failure
diagnosable without reconstructing the request from memory.

## Limits and honest interpretation

Calibration labels are evidence for six cases, not training data and not a
benchmark of universal visual quality. The six review outputs are preserved as
examples but have no post-hoc quality labels. The system only reasons from
visible pixels and supplied sources; it cannot determine rights, consent,
licensing, or external approval.

The useful claim is therefore engineering-focused: the repository provides a
small, reproducible, auditable workflow for a constrained visual review
decision, with quality and cost evidence attached to the frozen result.

## Reproduction

```bash
uv sync --locked
uv run --locked python -m pytest
uv run --locked visual-quality-gate final-evaluation --task-pack demo-task-pack --calibration-reviews runs/improved_v1/reviews.jsonl --review-reviews runs/improved_v1_review_v2/reviews.jsonl --labels demo-task-pack/calibration_labels.jsonl --candidate-id improved_v1 --output runs/improved_v1/final_evaluation.json
```

The final command is offline. A provider key and a paid external call are only
needed when producing a new review run.
