# CLAUDE.md

Notes for coding agents. User-facing docs live in README.md / docs/README.ru.md / docs/README.zh-CN.md (translations sit in `docs/` to keep the root clean; their relative links start with `../`) — keep all three in sync when behaviour changes (the Chinese one uses the English GIF).

Brand spelling in prose, logs and messages: **PICOOC** (all caps, as in the international app). Lowercase only in identifiers: repo/package/command names, `picooc.com`.

## Layout

Installable package `src/picooc2garmin/`, console scripts declared in `pyproject.toml` (short names on purpose; `sync` and `login` are taken by system commands, so don't use them):

| Command | Module | Purpose |
|---|---|---|
| `watcher` | `watcher.py` | Mail bot, container `ENTRYPOINT`: banner, IMAP polling, sync per e-mail |
| `signin` | `login.py` | Interactive Garmin sign-in, tokens → `$GARMIN_TOKENS` |
| `upload` | `sync.py` | Manual sync CLI. Flags: `--dry-run`, `--yes` |
| `delete-weight`, `delete-bp` | `cleanup.py` | Manual, **destructive**: delete everything in Garmin within the export's date range. Export = newest PICOOC e-mail in the mailbox (or a file argument). Dry run unless `--apply`; `--reupload` marks that e-mail unread so the bot re-uploads |

- `env.py` — `flag()` for boolean env vars (true/1/yes/on/да, false/0/no/off/нет) and `state_dir()` (`$GARMIN_TOKENS`: Garmin session plus the bot's own files listed in `OWN_FILES` — `check_tokens` must not mistake them for a session).
- `prompt.py` — terminal input: `secret()` echoes `*` per character (getpass shows nothing and users can't tell if a paste worked), `ask()`/`clean()` strip bracketed-paste markers `ESC[200~`/`ESC[201~` that web consoles (Portainer/xterm.js) insert.
- `garmin.py` — shared login (tokens first, interactive fallback only with a TTY).
- `sync.py` also exposes the library API the bot uses in-process: `load_exports`, `plan`, `upload`, `describe`.
- `notify.py` — Telegram via Bot API with stdlib `urllib` (no extra dependency). Each user uses **their own bot** (a shared bot would mean sharing its token). `TELEGRAM_CHAT` may be a username: resolved through `getUpdates` after the user sends `/start`, cached in `$GARMIN_TOKENS/telegram_chat.json`. Telegram failures must never crash the bot. `TELEGRAM_API_URL` (a bare domain, default `api.telegram.org`; `https://` is prepended when there's no scheme; plain `http://` is refused — the token is part of the URL) points to a reverse proxy where Telegram is blocked — the user's bot server is in Russia and goes through an nginx proxy on another server (nginx example in README).
- `windows/` — niche manual-run option: `upload.bat` (runs the `upload.exe` console script pip creates in `.venv\Scripts`) + README in three languages (`README.md`, `README.ru.md`, `README.zh-CN.md`; each main README links to its own language). There is no `tools/` folder any more: the delete scripts became the console commands above so they work inside the container (the user runs them from the Portainer console).

## PICOOC data quirks (verified against real data)

- Export is **xlsx even when the file is named `.csv`**.
- **Everything textual is localized** by the app language: column headers, attachment file names (`Health data file.xlsx` / `Файл данных о здоровье.xlsx`), e-mail subject and body. Only the sender address is stable. Column order was verified identical in EN and RU exports.
- Columns are recognized by count and order (`WEIGHT_COLUMNS` 11 cols, `BP_COLUMNS` 5 cols in `sync.py`) plus a sanity check of the values — never by header text, file name or subject. Local mode (`find_in_downloads`) also picks files by content.
- **Weight timestamps are UTC+8** (China). **Blood pressure timestamps are the phone's local time** (`TZ`, default Europe/Moscow). Don't unify them.
- Garmin mobile app shows only Index S2 metrics (weight, BMI, fat %, skeletal muscle, bone, water %); visceral fat is stored and shown on the web only. Verified with a real Index S2 screenshot (RU label «Масса скелетных мышц», 35.4 kg at 93.8 kg / 30.1% fat ≈ 38% of weight — skeletal, not lean mass).
- Garmin's extra body-composition fields (visceral fat, metabolic age, muscle mass) come from the Tanita BC-1000 ANT+ era. Visceral fat uses Tanita's 1–59 scale (1–12 healthy); PICOOC's own app thresholds differ (≤6 normal, 7–10 attention, 11+ high). We pass PICOOC's number unconverted — no published mapping; README shows PICOOC's thresholds. Tanita's "muscle mass" was near lean mass; Index S2 writes skeletal muscle to the same field.
- **Fields that don't fully match Garmin's meaning are switchable** (`env.flag`, both default on): `UPLOAD_LEAN_MASS` → Garmin `muscle_mass` = weight × (100 − fat%) / 100, i.e. lean body mass, the value PICOOC writes to Health Connect (Garmin labels the field «Масса скелетных мышц»; Index S2 fills it with skeletal muscle ≈38% of weight, Tanita filled it with near-lean mass — the user chose lean mass on by default, documented in README → Good to know). `UPLOAD_VISCERAL_FAT` → PICOOC visceral index on PICOOC's scale. Keep README explaining both the mismatch and the reason. `Muscles(%)` from the export (= 100 − fat% − bone%) is never uploaded. Real skeletal muscle isn't in the export (one sheet, 11 columns, nothing hidden); deriving it was tried (9 app screenshots, one man): `Muscles(%)` = water% + protein% exactly; best fit ≈ 0.884·water% + 0.942·bone + 0.072·years since 2020 − 8.69, leave-one-out error up to 0.14 pp — shelved, unknown inputs (height, sex, age).
- `Metabolic age` is not uploaded: Garmin stores it ×(ms per year) and the web UI shows garbage. Garmin mobile app doesn't show it at all.
- `BMR(kcal)` is not uploaded: Garmin accepts `basal_met` in the FIT file but drops it — weigh-ins uploaded with BMR read back (Personal API, Dec 2026) have no BMR field at all. Garmin returns: weight, bmi, bodyFat, bodyWater, boneMass, muscleMass, physiqueRating, visceralFat, metabolicAge.
- `Arrhythmia` has no Garmin field.
- Exports arrive from `service_int@picooc.com`.

## Garmin

- Access via unofficial `python-garminconnect` (browser-like login; Cloudflare-sensitive, may break — first fix is upgrading the library).
- 2FA by e-mail is mandatory and can't be disabled. The code often doesn't arrive on the first try: empty input in `signin` restarts the login so Garmin sends a new code (`_ResendCode` is a `BaseException` on purpose — the library wraps any `Exception` from the MFA prompt). A code requested from a browser login (private tab) also works.
- FIT/weigh-in uploads **never replace** existing entries — re-uploading creates duplicates. Dedup is ours: match by timestamp ±2 min before uploading. Never add delete logic to the bot (`watcher`): deleting from Garmin happens only in the manual `delete-*` commands.
- `get_weigh_ins` range works in ≤365-day chunks, blood pressure in 90-day chunks.

## Notifications & mailbox

- Kinds and defaults: `NOTIFY_GARMIN_AUTH` on, `NOTIFY_ERRORS` on, `NOTIFY_WEIGHT` off, `NOTIFY_BP` off, `NOTIFY_STARTUP` off, `NOTIFY_UPDATE` on. At startup one summary is sent (version + commit date, mail/Garmin/Telegram status, poll interval, enabled kinds): kind `update` if the version differs from `$GARMIN_TOKENS/version.txt` (written on every start; message includes the commit subject), otherwise `startup`. CI passes `APP_VERSION`/`APP_DATE`/`APP_COMMIT` build args. Each fires once per state change, never per poll.
- Telegram is checked hourly (`notify.check`, every poll while down or while messages are queued). Undelivered messages are queued (max 20) and flushed on recovery; availability changes are logged once via `notify.on_change`.
- Garmin session is checked daily (every poll while logged out). On recovery `FAILED` is cleared so e-mails that failed because of the logout are retried at once. Any other failed e-mail stays unread and is retried every `RETRY_EVERY` (1 h); a repeat of the same error is neither logged nor notified.
- Mailbox cleanup: after processing, keep the newest `KEEP_EMAILS` (default 10) **seen** export e-mails per kind; an e-mail with both kinds is deleted only when surplus for both. Deleting e-mails is fine — deleting Garmin data from the bot is not.
- IMAP uses UIDs (`imap.uid(...)`), not sequence numbers — required once messages get expunged.
- Every IMAP connection goes through `watcher.mailbox()`: `imaplib.IMAP4_SSL` **does not verify certificates** unless given `ssl.create_default_context()`, and has no timeout by default. Never call `IMAP4_SSL` directly.
- Trust boundary: the `From` header is forgeable, so attachments are untrusted input — size limits (`MAX_ATTACHMENT_BYTES`, `sync.MAX_EXPORT_BYTES`), subject passed through `prompt.clean` before logging, sender matched exactly (`allowed`). README → Good to know states the spoofing limitation.

## Logging contract

- Startup: banner with mailbox + Garmin login status (green/red with the error text) and latest weight/BP.
- Every notification attempt is logged with its variable: sent / queued / disabled (`notify.on_send`). Startup notifications (Garmin auth, startup check) are sent **after** the banner so log lines don't break it.
- Uploads are logged as a tree **as they happen** (a full-history upload takes many minutes, the user must see progress): `⬆ Загружаю в Garmin: N записей` first, then one `├ ✓ [i/N] …` row right after each upload, `└` on the last. No "waiting for mail" line — the banner already shows the poll interval.
- After that the log stays quiet: uploads (with total rows per export as diagnostics), deleted old e-mails, processing errors, mail/Garmin outage and recovery (once per state change). No per-poll lines.
- Timestamps in local time (`TZ`). Container runs as PID 1 — keep the SIGTERM handler.

## Build & release

- Image is built **only by GitHub Actions** → `ghcr.io/rykov7/picooc2garmin:latest` (amd64 + arm64). The user's Portainer can't build images.
- The repository is SHA-1 (standard). It replaced an earlier SHA-256 repo `picooc-garmin-sync`, which broke `actions/checkout` and Portainer's Repository stacks — never create SHA-256 repos.
- Portainer deploys straight from the repository (Stacks → Repository, `compose.yaml`); keep `compose.yaml` self-contained with every setting as `${VAR:-default}`, and `.env.example` (plain `NAME=value`, no comments — users paste it into Portainer's Advanced mode) in sync with it. `pull_policy: always` replaces Portainer's paid Re-pull image option when polling redeploys.
- `APP_VERSION` build arg = commit SHA from CI; the startup banner shows its first 7 chars so the running version is visible in logs.
- Image name must be lowercase (`rykov7`, while the GitHub owner is `Rykov7`).
- Base image `python:3.14-slim-trixie`; runs as non-root user `app` (uid 10001), `/tokens` owned by it.
- Dependencies, pip-tools style: `requirements/requirements.in` is the single source (also read by `pyproject.toml` via dynamic dependencies). Regenerate pins with
  `uv pip compile requirements/requirements.in -o requirements/requirements.txt --universal --python-version 3.12 --no-header`
  (3.12 is the floor for local Windows users; the image runs 3.14). Never hand-edit `requirements.txt`. The image installs pins first, then the package with `--no-deps`.
- Stack file is `compose.yaml` (modern name), not `docker-compose.yml`.
- Personal exports (`*.xlsx`, `*.csv`, `*.fit`) must never be committed — they're in `.gitignore`.

## Testing & CI

- `pytest` suite in `tests/`, no network: synthetic PICOOC exports are generated by `tests/factories.py` (EN and RU headers, xlsx named `.csv`) — never commit real exports. Covers parsing/classification, UTC+8 vs local time, ±2 min dedup, uploaded fields and the `UPLOAD_*` switches, `env.flag`, `prompt` (pty test for the `*` echo), and `watcher.process` with a fake IMAP.
- `tests/test_garminconnect_contract.py` runs our calls against the **real** `python-garminconnect` with a fake HTTP client: catches signature/API changes and broken FIT encoding when the library is upgraded. It can't catch Garmin changing its sign-in — the running bot reports that (`NOTIFY_GARMIN_AUTH`).
- Run locally: `uv venv && uv pip install -r requirements/requirements.txt -r requirements/dev.txt && uv pip install --no-deps . && uv run --no-sync pytest`. `requirements/dev.in` is constrained by `requirements.txt` (`-c`).
- `.github/workflows/docker.yml`: tests on Python 3.12 and 3.14, the image is built only after they pass (PRs: tests only). `packages: write` is granted to the `build` job only.
- `.github/workflows/deps.yml`: nightly at 00:17 UTC (03:17 MSK) `uv pip compile --upgrade`; if pins changed, tests run on both Pythons, then it commits to `main` and dispatches `docker.yml` (a `GITHUB_TOKEN` push doesn't trigger workflows by itself). Portainer polling picks the new commit up. A failing run leaves `main` untouched and GitHub e-mails the owner.

## Docs rule

README states only what was verified (by test, by reading the code, or by the user). No guesses about how long sessions live, what "usually" happens, etc. — if it wasn't checked, leave it out or say plainly that it's unverified.
