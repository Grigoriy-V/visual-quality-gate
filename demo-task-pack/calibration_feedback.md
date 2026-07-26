# Calibration feedback

Evaluator-only comments for the initial calibration set. They are the human
evaluator's comments only; they are not input instructions for an image model
or reviewer.

| Case | Label | Rationale |
| --- | --- | --- |
| `cal-01` | ship | Ship. |
| `cal-02` | ship | Ship. |
| `cal-03` | reject | The bicycle or parking-arch geometry is broken. |
| `cal-04` | reject | The pants are red, a color outside the palette. |
| `cal-05` | ship or human review | Ship; human review is also acceptable because of the appearance of the board. |
| `cal-06` | ship | Ship. |

Palette precision is not calibrated tightly yet because the guide is still
being strengthened and the source model is not trained specifically for this
style.
