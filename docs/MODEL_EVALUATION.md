# Evaluation plan and current evidence

## Verified software checks
21 unit/API checks passed, 1 optional real-model check skipped. Synthetic landmarks exercise the same counter for all five exercises. The camera endpoint test replaces model detection with deterministic landmarks; it tests request handling, not neural inference.

## Before reporting model performance
1. Install the official model and optional dependencies; identify model version and machine/OS.
2. Verify one image/frame can be processed and that camera permission and overlays behave correctly.
3. With consenting participants, record manually counted reps and frame timing for the five exercises across different viewpoints and lighting. Avoid storing identifiable footage unless independently necessary and explicitly consented.
4. Report sample count, counting error (absolute difference), missed/extra counts, tracking coverage, and latency median/p95 per condition. Describe exclusions and occlusion failures.
5. Evaluate threshold changes on separate examples, not only examples used to tune thresholds.

No real-world model accuracy or frame-rate result is available yet. The current app is not a medical, safety or training-quality evaluator.
