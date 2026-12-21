# B33KO / Hark Open Build Verification

Build package prepared from the supplied complete source/specification HTML bundle.

## Source boundary

- Extracted 71 project files from the embedded source bundle.
- The original `b33ko-hark-suite.zip` was not supplied as a separate archive; this package is reconstructed from the source files embedded in the supplied HTML artifact.
- No live external credentials were supplied. Telegram polling, paid APIs, Google OAuth, Slack/SMS, Stripe, Ollama connectivity and public integrations are not claimed as live-verified.

## Changes made during this build

1. Fixed `main.py` so the documented direct launch command (`python main.py --web` / `--telegram`) works with package-relative imports.
2. Removed the Dockerfile's `|| true` around dependency installation so a failed dependency install cannot silently produce a misleading image.
3. Corrected container networking: the dashboard binds inside the container to `0.0.0.0`, while Compose publishes it only on host loopback; the app uses the Compose service hostname `ollama` for model access.
4. Added dashboard and Telegram run instructions to the README.

## Verification performed

- Python unit/integration suite: 32 tests passed, 0 failures, 0 errors, 0 skips.
- Live local HTTP smoke test of the dashboard process:
  - `GET /` returned HTTP 200.
  - Unauthenticated `GET /api/status` returned HTTP 401.
  - Authenticated `GET /api/status` returned HTTP 200.
  - Status reported 29 registered runtime tools in this local configuration.
- Server was started with the job runner disabled for the smoke test; this does not verify persistent background execution in a production deployment.

## Known limitations

- SQLite ResourceWarnings were emitted by tests for some unclosed database connections; tests still passed. This should be cleaned up in a follow-up.
- External services have not been live-verified.
- The skill catalogue includes Blueprint and Record only entries; these are not executable skills merely because they are catalogued.
- The dashboard's successful HTTP response does not establish that every UI control or external integration is operational.
- Docker image build and compose startup were not run in this environment.

## Run

See `README.md`. Start locally from `hark-open/` with `python main.py --web` or `python main.py --telegram` after configuring `.env`.
