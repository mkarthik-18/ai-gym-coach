# FormCoach — AI Real-Time Gym Coach

A local computer-vision workout studio that estimates body landmarks, tracks joint movement and counts repetitions. Built as a standalone, course-inspired educational project with AI-assisted development, using a new FastAPI backend and responsive browser interface.

> **Status:** Local prototype. The synthetic demo, geometry, session API and history tests pass. Real webcam inference, accuracy evaluation, interactive browser testing and deployment still require verification.

## Features

- Five movement trackers: squat, push-up, biceps curl, shoulder press and lunge.
- Optional MediaPipe Pose Landmarker (33 estimated landmarks) and live 2D skeleton overlay.
- Visibility-aware side selection; aspect-corrected joint angles and debounced repetition state machine.
- Configurable set/rep targets, live counts, approximate angle cues and optional browser voice announcements.
- Clearly labeled synthetic demo, with no camera or neural-model requirement.
- SQLite workout summaries, filtering by camera/demo and deletion for the current browser.
- Same-origin frontend and backend, bounded frame sizes, request limits, no stored frames.

## Run locally (macOS / Linux)

Use Python 3.11 or 3.12 as a starting point; availability of optional MediaPipe wheels varies by OS/architecture. This project was core-tested under Python 3.12. No Node.js, API key or .env is needed.

```bash
git clone https://github.com/mkarthik-18/ai-gym-coach.git
cd ai-gym-coach
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m uvicorn formcoach.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. FastAPI serves the frontend at the same address; do not open the HTML directly or start a second frontend server. Choose a movement, adjust the demonstration targets, then click **Start synthetic demo**. It uses generated test landmarks, not AI predictions or exercise footage.

### Enable real camera mode

Stop the server with Ctrl+C. In the activated virtual environment:

```bash
python -m pip install -r requirements-pose.txt
```

Download the **Full** Pose Landmarker model using the model section of the [official MediaPipe documentation](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker). Save it as `models/pose_landmarker_full.task`. The official documentation currently points to the [Full model download](https://huggingface.co/litert-community/MediaPipe-PoseLandmarker-Full/resolve/main/pose_landmarker_full.task).

Restart the server with the same Uvicorn command, refresh the page, click **Start camera tracking**, and allow browser camera access. Keep the selected limb visible. A configured model status means dependencies and file are present, not that inference has already passed.

On Windows PowerShell, use `py -3.12 -m venv .venv` then `.\.venv\Scripts\Activate.ps1`, and run the same pip/Uvicorn commands. If MediaPipe installation fails, check the official Python setup documentation and wheel compatibility; try a clean supported Python environment and do not force incompatible packages.

### Optional configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `FORMCOACH_MODEL` | `models/pose_landmarker_full.task` | Alternative local pose model path |
| `FORMCOACH_DB` | `data/formcoach.sqlite3` | SQLite path |
| `FORMCOACH_SECURE_COOKIE` | `false` | Set true only on HTTPS |

The app creates a browser-specific HTTP-only cookie and stores a hash, not the original token, in history. This is **not an account/authentication system**. Keep the server bound to localhost. Losing the cookie means the browser cannot find its prior history using the app; local database deletion removes all local summaries. Do not publish the database.

## Tech stack

| Layer | Technology |
| --- | --- |
| UI | HTML, CSS, JavaScript, Canvas, browser MediaDevices and Speech Synthesis |
| API | Python, FastAPI, Uvicorn |
| Computer vision | MediaPipe Pose Landmarker (optional), NumPy, Pillow |
| Counting | 2D geometry, visibility filtering, hysteresis and finite-state machine |
| Persistence | SQLite |
| Tests | unittest, FastAPI TestClient, HTTPX |

## Flow

```mermaid
flowchart LR
    A[Browser webcam] --> B[Bounded JPEG frame]
    B --> C[FastAPI]
    C --> D[MediaPipe pose model]
    E[Synthetic landmarks] --> F[Geometry and rep tracker]
    D --> F
    F --> G[Live metrics and overlay]
    F --> H[SQLite session summary]
    H --> I[History UI]
```

The algorithm uses projected image coordinates scaled by width/height, computes a dot-product angle, locks a visible tracking side, then counts only a stable start → target → return cycle. Thresholds are heuristic, not clinically validated. See [ARCHITECTURE.md](ARCHITECTURE.md).

## Project layout

```text
formcoach/       API, vision adapter, tracking, sessions, persistence
web/             Browser frontend: HTML, CSS, JS
models/          Official model instructions (weights excluded)
tests/           Geometry, frame, API and optional inference checks
docs/            References and evaluation plan
PRD.md           Product requirements
ARCHITECTURE.md  Architecture and sequence diagrams
RULES.md         Engineering and security standards
DESIGN.md        UI/UX design system
TASK.md          Completed and pending tasks
```

## Tests

```bash
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
```

Verified here: **21 passed, 1 skipped** (optional MediaPipe initialization/blank-frame test). The camera endpoint test uses stubbed pose outputs, not real inference. JavaScript syntax and Python compilation checks passed. No accuracy, FPS, training or clinical claims are made.

## Screenshots

Real browser screenshots are pending local verification. After running the application, capture the idle studio, synthetic demo, live camera mode (only if comfortable sharing) and session history. Save approved images under `docs/screenshots/` and add README image links. No mock screenshot is represented as a live result.

## Limitations and safety

- Confidence, pose angles and rep counts depend on visibility, viewpoint and movement variation. They are not medical advice, an injury-risk assessment or proof of correct form.
- Track one person and one selected/visible side at a time. Limb occlusion can interrupt a cycle.
- Set targets are user-configurable count goals, not a prescribed training program.
- Camera frames are processed locally in memory and not persisted. Voice feedback depends on the browser/OS voice engine; no microphone is used. A configured voice may use an external OS/browser service.
- Workout state is in a single server process. Inactive sessions expire after 30 minutes; restarting the server drops active, unsaved sessions.
- No workout analytics accuracy, real-time latency or public-hosting reliability has been validated. Public hosting requires real authentication, HTTPS, resource limits, privacy review and deployment verification.

## Credits and references

The project concept and exercise feature list were inspired by the [Apna College AI Gym Coach course repository](https://github.com/shradha-khapra/ai-gym-coach). This standalone implementation uses a separately written FastAPI service, UI, state machine, tests and docs, with AI-assisted development. The tutorial source, images, fonts and model binaries are not redistributed.

The pretrained pose model is provided separately by MediaPipe; see [docs/REFERENCES.md](docs/REFERENCES.md). This repository does not claim to have trained the model. Review third-party package and model licenses before redistribution.
