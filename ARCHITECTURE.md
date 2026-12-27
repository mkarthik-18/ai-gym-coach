# System architecture

## Components

```mermaid
flowchart TB
  subgraph Browser
    UI[Workout controls and history]
    CAM[MediaDevices camera]
    ENC[JPEG encoder]
    CAN[Canvas overlay]
    VOICE[Optional speech]
  end
  subgraph Local Python process
    API[FastAPI routes / validation]
    REG[Bounded session registry]
    MODEL[Lazy MediaPipe VIDEO adapter]
    SIM[Synthetic landmarks]
    TRACK[Visibility / 2D geometry / state machine]
    DB[(SQLite summaries)]
  end
  CAM --> ENC --> API
  UI <--> API
  API --> REG
  REG --> MODEL --> TRACK
  REG --> SIM --> TRACK
  TRACK --> API --> CAN
  API --> VOICE
  REG --> DB
  DB --> API
```

The same origin serves all assets and API routes. A single worker owns in-memory workout sessions. Pixel coordinates are recovered from normalized landmarks by scaling x and y with frame width and height. The model uses VIDEO mode with monotonic timestamps.

## Session sequence

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as FastAPI
  participant R as Workout
  participant V as Pose or demo
  participant D as SQLite
  B->>A: POST /api/workouts
  A->>R: Validate and create
  A-->>B: Session ID and goals
  loop One frame at a time
    B->>A: frame or demo-step
    A->>R: Owner-scoped update
    R->>V: Infer landmarks or synthesize
    V-->>R: Landmarks
    R->>R: Visibility, geometry, count
    R-->>B: Pose and metrics
  end
  B->>A: End (or target reached)
  A->>R: Finish once
  R->>D: Insert unique summary
  A-->>B: Final snapshot
```

## Counting state machine

```mermaid
stateDiagram-v2
  [*] --> FindStart
  FindStart --> Ready: stable start zone
  Ready --> Return: stable target zone
  Return --> Ready: stable start zone; increment
  Ready --> FindStart: lost visibility or side change
  Return --> FindStart: lost visibility or side change
```

A threshold gap and two consecutive zone samples reduce jitter. Thresholds differ per exercise. Frames in the middle zone do not advance the state. Missing, degenerate or low-visibility geometry resets an incomplete cycle. Completed rep totals persist.

## API contract

| Method | Route | Description |
|---|---|---|
| GET | /health | Process liveness |
| GET | /api/status | Model file/package readiness, not inference proof |
| GET | /api/exercises | Supported keys and view hints |
| POST | /api/workouts | Start with exercise, side, mode, sets, reps |
| GET | /api/workouts/active | Restore active session |
| POST | /api/workouts/{id}/frame | JSON base64 JPEG/PNG |
| POST | /api/workouts/{id}/demo-step | Generate next synthetic sample |
| POST | /api/workouts/{id}/end | Idempotent end while session retained |
| GET | /api/history | Recent browser-specific summaries (max 200) |
| DELETE | /api/history | Clear own summaries when inactive |

## Data and operational boundaries
SQLite has a unique workout ID and owner-token hash, exercise, mode, side, targets, counted reps, completed sets, duration, completion flag and UTC end time. No frame, audio, name, landmark or identifier from a pose is saved.
Registry capacity 12, idle TTL 30 minutes (cleanup on subsequent registry access), one active session per owner, one concurrent frame update per session, minimum 75 ms camera interval. Browser schedules next frame after a response. A per-session model is closed at completion/eviction. Use one Uvicorn worker; process restart discards unsaved active state.

## Future architecture
For any multiuser deployment: actual auth, persistent job/session control, monitoring, resource quotas, secure transport, abuse prevention, consent/retention controls and independent model evaluation.
