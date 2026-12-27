# UI/UX design system

## Visual direction
Dark, sport-oriented studio with a warm orange accent. Focus on the live monitor and readable numbers, not unnecessary dashboard widgets. System fonts; no unlicensed custom fonts or tutorial images.

| Token | Value | Purpose |
|---|---|---|
| Background | #101113 | Main canvas |
| Surface | #191b1e | Studio cards |
| Outline | #303236 | Separators |
| Foreground | #f4f3f0 | Primary text |
| Muted | #a2a6ad | Supporting content |
| Accent | #ff713f | Actions and rep totals |
| Success | #79d9af | Tracked state |
| Radius | 16px cards / 8-10px inputs | Consistent shape |

## Layout
Wide screens: setup, motion monitor, metrics; history below. Tablet: setup/monitor with full-width metrics. Mobile: stacked panels and scrollable table. Numbers use tabular figures to avoid layout shifts.

## Interaction and states
- Idle: explanatory placeholder and available mode controls.
- Missing model: camera button disabled with setup guidance. Demo still usable.
- Active: lock plan, update count and angles, show demo/camera mode.
- Paused: resume or end; no silent camera requests on reload.
- Tracking loss: show waiting for pose, never fabricate points.
- Finished: final count and saved status; history refresh.
- Failure: explicit error message and recoverable workflow.

## Accessibility
Semantic form controls, visible keyboard focus, status/alert text, opt-in voice feedback, reduced-motion preference, text labels in addition to state color. Interactive browser and screen-reader validation are pending.
