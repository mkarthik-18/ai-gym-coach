# Project task tracker

Status: core prototype implemented; actual camera acceptance pending.

## Completed and verified
- [x] Review course reference and design standalone implementation.
- [x] FastAPI service and static responsive frontend assets.
- [x] Geometry, all five exercise configurations, visibility and side lock, stable rep counting.
- [x] Deterministic synthetic demo with separate labeling.
- [x] Optional MediaPipe adapter and model readiness check.
- [x] Browser camera capture, canvas overlay, optional voice feedback implementation.
- [x] Session targets, finish/save, history, cookie isolation, deletion.
- [x] Frame size validation and same-origin security controls.
- [x] 21 passing automated core/API tests; one optional inference test skipped.
- [x] Python compilation and JavaScript syntax checks.
- [x] Product, architecture, engineering, design and setup documentation.

## Local acceptance checklist (pending)
- [ ] Clone fresh repository on Mac and install core requirements.
- [ ] Open studio in browser; verify responsive layout and keyboard controls.
- [ ] Start each synthetic demo; verify count, overlay, finish and history.
- [ ] Install optional MediaPipe + model and run optional inference smoke test.
- [ ] Validate real webcam permission, actual pose overlay and tracking for each exercise.
- [ ] Verify camera indicator switches off on session end/pause/navigation.
- [ ] Review projected angle cues and refine/calibrate thresholds with consented examples.
- [ ] Record actual latency and rep-count error metrics; report conditions and failures.
- [ ] Capture genuine, privacy-reviewed screenshots for README.
- [ ] Evaluate public deployment only after authentication, security and privacy work.

## Known limitations
No pretrained weights bundled. No real camera inference, browser E2E test, accuracy benchmark or public deployment verified in development environment. Synthetic and stub tests are software evidence, not ML performance evidence. One local process; active sessions are not durable.
