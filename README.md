<div align="center">

# ⚖️ picooc-garmin-sync

**Your Picooc scale and blood pressure monitor — in Garmin Connect.**
One tap in the Picooc app, and the data shows up in Garmin as if you owned a Garmin Index scale.

[![Docker image](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml/badge.svg)](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml)
[![ghcr.io](https://img.shields.io/badge/ghcr.io-picooc--garmin--sync-2496ED?logo=docker&logoColor=white)](https://github.com/Rykov7/picooc-garmin-sync/pkgs/container/picooc-garmin-sync)
![Python](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**English** · [Русский](README.ru.md)

</div>

---

## Contents

- [What it does](#what-it-does)
- [How to sync](#how-to-sync)
- [Installation](#installation)
  - [Portainer](#portainer)
  - [Docker Compose](#docker-compose)
  - [Garmin sign-in](#garmin-sign-in)
- [Configuration](#configuration)
- [Good to know](#good-to-know)
- [Run locally on Windows](#run-locally-on-windows)

## What it does

Picooc has no Garmin integration, but it can e-mail you an export of your data.
This bot reads those e-mails and uploads to Garmin Connect only the measurements that aren't there yet.

```mermaid
flowchart LR
    A["📱 Picooc app<br/>Export"] -- e-mail --> B["📬 Mailbox"]
    B -- IMAP --> C["🤖 picooc-garmin-sync"]
    C -- new measurements only --> D["⌚ Garmin Connect"]
```

| | Synced to Garmin |
|---|---|
| ⚖️ **Weight** | weight, body fat %, body water %, bone mass, visceral fat, BMR, BMI |
| 🩺 **Blood pressure** | systolic, diastolic, pulse |

## How to sync

<img src="docs/picooc-export.gif" alt="Picooc export walkthrough" width="260" align="right">

In the Picooc app:

1. Open the **Me** tab → **Health Data Settings**.
2. Tap **Body Data** (weight) or **Blood Pressure Data**.
3. Check that your e-mail is shown, tick the **responsibility agreement** box and tap **Confirm**.

That's it. Within a few minutes the new measurements appear in Garmin Connect.
Weight and blood pressure are exported separately — repeat the steps for each one you need.

<br clear="right">

## Installation

You need a server with Docker, a mailbox that receives the Picooc exports (the e-mail of your Picooc account; a dedicated one is best) and a Garmin Connect account.

### Portainer

1. **Stacks → Add stack → Web editor**, paste [`docker-compose.yml`](docker-compose.yml).
2. Fill in the **Environment variables** (see [Configuration](#configuration)).
3. **Deploy the stack**, then [sign in to Garmin](#garmin-sign-in).

To update: **Pull and redeploy**.

### Docker Compose

```sh
curl -O https://raw.githubusercontent.com/Rykov7/picooc-garmin-sync/main/docker-compose.yml
cat > .env <<'EOF'
IMAP_USER=name@mail.ru
IMAP_PASSWORD=app-password
EOF
docker compose up -d
```

To update: `docker compose pull && docker compose up -d`.

### Garmin sign-in

Once, after the first start:

```sh
docker exec -it picooc-sync python login.py
```

(in Portainer: container → **Console** → `/bin/sh` → `python login.py`)

Enter your Garmin e-mail, password and, if enabled, the 2FA code.
The password is not stored — only the session tokens, in the `garmin_tokens` volume. They last for months; when they expire, run `login.py` again and restart the container.

## Configuration

| Variable | Required | Description |
|---|:---:|---|
| `IMAP_USER` | ✅ | Mailbox that receives the exports |
| `IMAP_PASSWORD` | ✅ | App password for that mailbox (not the main password) |
| `PICOOC_FROM` | | Sender of the Picooc e-mails, default `service_int@picooc.com` |
| `IMAP_HOST` | | IMAP server, default `imap.mail.ru` (`imap.gmail.com`, `imap.yandex.ru`, …) |
| `POLL_SECONDS` | | Mailbox check interval, default `300` |
| `TZ` | | Time zone for logs and blood pressure times, default `Europe/Moscow` |

## Good to know

- ✅ **Nothing is deleted or overwritten** — only missing measurements are added (matched by time ±2 min).
- 📬 A processed e-mail is marked as read. If something fails, it stays **unread**; details are in the container logs.
- 📝 The log stays quiet: a startup summary (mailbox, Garmin account, latest data), then only uploaded measurements and errors.
- 🕗 Picooc exports **weight** times in UTC+8 and **blood pressure** in local time — both are converted to real time.
- 🚫 **Metabolic age** and **muscle %** are not uploaded: Garmin web shows metabolic age as garbage, and Picooc's muscle % is closer to lean mass than to skeletal muscle.
- ⚠️ Garmin access uses the unofficial [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) library. If Garmin changes its sign-in, the bot may stop working until the library is updated.

## Run locally on Windows

No server? The same sync works as a script:

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
picooc_to_garmin.bat            :: picks up the latest exports from Downloads
picooc_to_garmin.bat --dry-run  :: only show what would be uploaded
```

<sub>`tools/` holds one-off scripts used for the initial history import. They **delete** data — read them before running.</sub>
