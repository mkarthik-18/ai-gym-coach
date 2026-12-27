# Product requirements — FormCoach

## Goal
Give a learner a local computer-vision studio for observing movement, counting repetitions and understanding pose estimation. The prototype must also work without a webcam model through an explicitly synthetic test mode.

## Users and scope
- Portfolio learner exploring applied ML, frontend integration and backend state.
- Local single-browser user reviewing their own movement estimates.
- Out of scope: medical assessment, prescribed exercise programs, personal trainer replacement, real accounts, multi-person counting, cloud video storage and public deployment.

## Functional requirements

| ID | Requirement | Acceptance |
|---|---|---|
| FR1 | Exercise selection | All five exercises available; selected limb and target counts configurable. |
| FR2 | Synthetic demo | Rep cycle runs with generated landmarks; no camera/model needed; history marked demo. |
| FR3 | Camera | Request permission on start/resume; model missing produces clear setup state; stop tracks on end/error. |
| FR4 | Pose metrics | Display visible landmarks, primary joint angle, secondary estimate and selected side. |
| FR5 | Rep count | Count only stable start-target-return transitions; reset partial cycle on tracking loss. |
| FR6 | Session | One active session per browser; end/save, auto-complete, recover active session after refresh. |
| FR7 | History | Persist completed/ended summaries, separate demo/camera, allow clear. |
| FR8 | Feedback | Text cues always visible; user may opt in to browser voice announcements. |

## Non-functional requirements
- Responsive layout, keyboard-accessible controls, error and status feedback.
- No images or landmarks written to persistent storage.
- Limit input frames to 500 KB and 1 MP; reject invalid inputs.
- Same-origin API, HTTP-only browser token and bounded active sessions.
- Explicit model setup and local instructions; no required cloud key.
- Document unverified areas and course inspiration.

## Success criteria
Core pass: automated synthetic movement tests, history/API tests, syntax checks.
Release gate: user-run browser/camera acceptance, model compatibility, representative evaluation and real screenshots. No hard-coded or invented accuracy target.
