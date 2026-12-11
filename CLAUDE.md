# CLAUDE.md

Notes for coding agents. User-facing docs live in README.md / README.ru.md — keep both in sync when behaviour changes.

## Layout

Installable package `src/picooc_garmin_sync/`, console scripts declared in `pyproject.toml`:

| Command | Module | Purpose |
|---|---|---|
| `picooc-garmin-sync` | `watcher.py` | Mail bot, container `ENTRYPOINT`: banner, IMAP polling, sync per e-mail |
| `picooc-garmin-login` | `login.py` | Interactive Garmin sign-in, tokens → `$GARMIN_TOKENS` |
| `picooc-to-garmin` | `sync.py` | The sync itself. Flags: `--dry-run`, `--yes`, `--quiet` (print only uploaded rows; the bot relies on lines starting with `✓`) |

- `garmin.py` — shared login (tokens first, interactive fallback only with a TTY).
- The bot runs the sync as a subprocess (`python -m picooc_garmin_sync.sync`).
- `windows/` — niche manual-run option (bat + README). `tools/` — one-off **destructive** cleanup scripts from the initial import; not in the image.

## Picooc data quirks (verified against real data)

- Export is **xlsx even when the file is named `.csv`**.
- **Everything textual is localized** by the app language: column headers, attachment file names (`Health data file.xlsx` / `Файл_данных_о_здоровье.xlsx`), e-mail subject and body. Only the sender address is stable. Column order was verified identical in EN and RU exports.
- Columns are recognized by count and order (`WEIGHT_COLUMNS` 11 cols, `BP_COLUMNS` 5 cols in `sync.py`) plus a sanity check of the values — never by header text, file name or subject. Local mode (`find_in_downloads`) also picks files by content.
- **Weight timestamps are UTC+8** (China). **Blood pressure timestamps are the phone's local time** (`TZ`, default Europe/Moscow). Don't unify them.
- `Muscles(%)` is closer to lean mass than skeletal muscle — not uploaded on purpose.
- `Metabolic age` is not uploaded: Garmin stores it ×(ms per year) and the web UI shows garbage. Garmin mobile app doesn't show it at all.
- `Arrhythmia` has no Garmin field.
- Exports arrive from `service_int@picooc.com`.

## Garmin

- Access via unofficial `python-garminconnect` (browser-like login; Cloudflare-sensitive, may break — first fix is upgrading the library).
- 2FA by e-mail is mandatory and can't be disabled. The code often doesn't arrive on the first try: empty input in `picooc-garmin-login` restarts the login so Garmin sends a new code (`_ResendCode` is a `BaseException` on purpose — the library wraps any `Exception` from the MFA prompt). A code requested from a browser login (private tab) also works.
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
- Base image `python:3.14-slim-trixie`; runs as non-root user `app` (uid 10001), `/tokens` owned by it.
- Dependencies, pip-tools style: `requirements/requirements.in` is the single source (also read by `pyproject.toml` via dynamic dependencies). Regenerate pins with
  `uv pip compile requirements/requirements.in -o requirements/requirements.txt --universal --python-version 3.12 --no-header`
  (3.12 is the floor for local Windows users; the image runs 3.14). Never hand-edit `requirements.txt`. The image installs pins first, then the package with `--no-deps`.
- Stack file is `compose.yaml` (modern name), not `docker-compose.yml`.
- Personal exports (`*.xlsx`, `*.csv`, `*.fit`) must never be committed — they're in `.gitignore`.

## Testing

No test suite. Install the package into a venv (`pip install -r requirements/requirements.txt && pip install --no-deps .`), put a stub `garminconnect` module on `PYTHONPATH` (fake `Garmin` with `login`, `get_full_name`, `get_latest_weight`, `get_weigh_ins`, `get_blood_pressure`, `add_body_composition`, `set_blood_pressure`) and use a real Picooc export: run `picooc-to-garmin --dry-run`, and call `watcher.process()` with a fake IMAP object.
