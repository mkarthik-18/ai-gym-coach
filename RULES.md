# Development and security standards

- Use Python 3.11/3.12-compatible code and small, testable modules. Prefer explicit schemas and pure geometry functions.
- Keep the core demo install independent of optional ML dependencies. Do not commit models, local databases, environment files, credentials or private camera captures.
- Use the official model download and document dependency licenses. Do not remove upstream attribution or claim pretrained-model training.
- Validate all request fields. Limit requests to 800 KB, decoded images to 500 KB / 1 MP, JPEG or PNG only. Keep rate and session capacity checks.
- Never persist raw frames, landmarks or audio. Do not log camera request bodies.
- Keep API same-origin, require the custom mutation header, use strict SameSite/HTTP-only cookies, and render history via textContent rather than untrusted HTML. Cookie identity is not real authentication.
- Use localhost by default; no public internet exposure until HTTPS, auth, authorization, limits and privacy controls are reviewed.
- Model status must distinguish configuration from verified inference. Demo/stub outputs must never be presented as real model accuracy.
- Keep exercise cues descriptive, not diagnostic or prescriptive. No promises of correct form, injury prevention or medical advice.
- Test geometry, missing pose, side selection, boundaries, duplicate saves, owner isolation, and model-unavailable behavior before pushing.
- Update TASK.md, README and evaluation evidence after each verified milestone.
