# CLAUDE.md

Notes for coding agents. User-facing docs live in README.md / README.ru.md — keep both in sync when behaviour changes.

## Layout

- `app/mail_watcher.py` — container entrypoint: startup banner, IMAP polling, runs the sync per e-mail.
- `app/picooc_to_garmin.py` — the sync itself; also used standalone on Windows (`picooc_to_garmin.bat`).
  Flags: `--dry-run`, `--yes` (no prompt), `--quiet` (print only uploaded rows — the bot relies on lines starting with `✓`).
- `app/login.py` — one-off Garmin sign-in, stores tokens in `$GARMIN_TOKENS` (`/tokens` volume).
- `tools/` — one-off **destructive** cleanup scripts from the initial import. Not part of the image.

## Picooc data quirks (verified against real data)

- Export is **xlsx even when the file is named `.csv`**; detect type by columns (`Body weight(kg)` vs `Systolic pressure`), not by name.
- **Weight timestamps are UTC+8** (China). **Blood pressure timestamps are the phone's local time** (`TZ`, default Europe/Moscow). Don't unify them.
- `Muscles(%)` is closer to lean mass than skeletal muscle — not uploaded on purpose.
- `Metabolic age` is not uploaded: Garmin stores it ×(ms per year) and the web UI shows garbage. Garmin mobile app doesn't show it at all.
- `Arrhythmia` has no Garmin field.
- Exports arrive from `service_int@picooc.com`.

## Garmin

- Access via unofficial `python-garminconnect` (browser-like login; Cloudflare-sensitive, may break — first fix is upgrading the library).
- FIT/weigh-in uploads **never replace** existing entries — re-uploading creates duplicates. Dedup is ours: match by timestamp ±2 min before uploading. Never add delete logic to the bot.
- `get_weigh_ins` range works in ≤365-day chunks, blood pressure in 90-day chunks.

## Logging contract

- Startup: banner with mailbox + Garmin login status (green/red with the error text) and latest weight/BP.
- After that the log stays quiet: only uploaded measurements, processing errors, and mail outage/recovery (once per state change). No per-poll lines.
- Timestamps in local time (`TZ`). Container runs as PID 1 — keep the SIGTERM handler.

## Build & release

- Image is built **only by GitHub Actions** → `ghcr.io/rykov7/picooc-garmin-sync:latest` (amd64 + arm64). The user's Portainer can't build images.
- The repository uses the **SHA-256 object format**: `actions/checkout` doesn't support it, so the workflow does a manual `git init --object-format=sha256` + fetch. Keep it.
- Image name must be lowercase (`rykov7`, while the GitHub owner is `Rykov7`).
- Base image `python:3.14-slim-trixie` (Debian pinned explicitly).
- Dependencies, pip-tools style: edit `requirements/requirements.in`, then regenerate pins with
  `uv pip compile requirements/requirements.in -o requirements/requirements.txt --universal --python-version 3.12 --no-header`
  (3.12 is the floor for local Windows users; the image runs 3.14). Never hand-edit `requirements.txt`.
- Stack file is `compose.yaml` (modern name), not `docker-compose.yml`.
- Personal exports (`*.xlsx`, `*.csv`, `*.fit`) must never be committed — they're in `.gitignore`.

## Testing

No test suite. Verify with a stub `garminconnect` module on `PYTHONPATH` (fake `login`, `get_weigh_ins`, `get_blood_pressure`, `add_body_composition`, `set_blood_pressure`) and a real Picooc export, running `picooc_to_garmin.py --dry-run` and feeding `mail_watcher.process()` a fake IMAP object.
