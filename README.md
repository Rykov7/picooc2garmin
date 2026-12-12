<div align="center">

# 🔄 picooc-garmin-sync

**Your PICOOC scale and blood pressure monitor — in Garmin Connect.**
One tap in the PICOOC app, and your scale weigh-ins and blood pressure monitor readings show up in Garmin Connect with as much detail as Garmin can store.

[![Docker image](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml/badge.svg)](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml)
[![ghcr.io](https://img.shields.io/badge/ghcr.io-picooc--garmin--sync-2496ED?logo=docker&logoColor=white)](https://github.com/Rykov7/picooc-garmin-sync/pkgs/container/picooc-garmin-sync)
![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)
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
- [Notifications](#notifications)
- [Good to know](#good-to-know)
- [Health Connect](#health-connect)
- [Run locally on Windows](#run-locally-on-windows)
- [Tools](#tools)

## What it does

PICOOC has no Garmin integration, but it can e-mail you an export of your data.
This bot reads those e-mails and uploads to Garmin Connect only the measurements that aren't there yet.

<p align="center">📱 <b>PICOOC</b> app → 📬 e-mail → 🤖 <b>picooc-garmin-sync</b> → ⌚ <b>Garmin Connect</b></p>

| | Synced to Garmin |
|---|---|
| ⚖️ **Weight** | weight, body fat %, body water %, bone mass, visceral fat, BMR, BMI |
| 🩺 **Blood pressure** | systolic, diastolic, pulse |

## How to sync

<img src="docs/picooc-export.gif" alt="PICOOC export walkthrough" width="260" align="right">

In the PICOOC app:

1. Open the **Me** tab → **Health Data Settings**.
2. Tap **Body Data** (weight) or **Blood Pressure Data**.
3. Check that your e-mail is shown, tick the **responsibility agreement** box and tap **Confirm**.

That's it. Within a few minutes the new measurements appear in Garmin Connect.
Weight and blood pressure are exported separately — repeat the steps for each one you need.

<br clear="right">

## Installation

You need a server with Docker, a mailbox that receives the PICOOC exports (the e-mail of your PICOOC account; a dedicated one is best) and a Garmin Connect account.

### Portainer

1. **Stacks → Add stack → Web editor**, paste [`compose.yaml`](compose.yaml).
2. Fill in the **Environment variables** (see [Configuration](#configuration)).
3. **Deploy the stack**, then [sign in to Garmin](#garmin-sign-in).

To update: **Pull and redeploy**.

### Docker Compose

```sh
curl -O https://raw.githubusercontent.com/Rykov7/picooc-garmin-sync/main/compose.yaml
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
docker exec -it picooc-sync picooc-garmin-login
```

(in Portainer: container → **Console** → `/bin/sh` → `picooc-garmin-login`)

Enter your Garmin e-mail, password and the code Garmin e-mails you.
The code often doesn't arrive the first time: press **Enter** on an empty line to request a new one. You can also request it by signing in at connect.garmin.com in a private browser tab — that code works here too.
The password is not stored — only the session tokens, in the `garmin_tokens` volume. They last for months; when they expire, run `picooc-garmin-login` again — the bot picks up the new session by itself.

## Configuration

| Variable | Required | Description |
|---|:---:|---|
| `IMAP_USER` | ✅ | Mailbox that receives the exports |
| `IMAP_PASSWORD` | ✅ | App password for that mailbox (not the main password) |
| `PICOOC_FROM` | | Sender of the PICOOC e-mails, default `service_int@picooc.com` |
| `IMAP_HOST` | | IMAP server, default `imap.mail.ru` (`imap.gmail.com`, `imap.yandex.ru`, …) |
| `POLL_SECONDS` | | Mailbox check interval, default `300` |
| `TZ` | | Time zone for logs and blood pressure times, default `Europe/Moscow`. Any [tz database name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones#List) (copy from the *TZ identifier* column) |
| `KEEP_EMAILS` | | Processed export e-mails kept per type (weight / blood pressure), older ones are deleted. Default `10`, `0` keeps all |

## Notifications

Optional Telegram alerts from **your own** bot.

1. Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`) and copy its token.
2. Open your bot in Telegram and send it `/start` — bots can only message people who have started them.
3. Set the variables and redeploy:

| Variable | Default | When it fires |
|---|:---:|---|
| `TELEGRAM_BOT_TOKEN` | — | Bot token from BotFather |
| `TELEGRAM_CHAT` | — | Your `@username` or numeric chat id |
| `TELEGRAM_API_URL` | `https://api.telegram.org` | Bot API address. Set it to your own reverse proxy if Telegram is blocked from the server (see below) |
| `NOTIFY_GARMIN_AUTH` | `true` | Garmin session expired — the message contains the command to sign in again |
| `NOTIFY_ERRORS` | `true` | Mailbox unavailable, or an export e-mail couldn't be processed |
| `NOTIFY_WEIGHT` | `false` | New weigh-ins were uploaded (date, weight, body fat) |
| `NOTIFY_BP` | `false` | New blood pressure readings were uploaded |
| `NOTIFY_STARTUP` | `false` | Bot started and Telegram is reachable (direct or via proxy) — handy to confirm the setup |

<details>
<summary>Telegram blocked on your server? Proxy it through another one</summary>

On a server where Telegram is reachable, add an nginx reverse proxy (then `certbot --nginx -d tg.example.com`) and set `TELEGRAM_API_URL=https://tg.example.com`:

```nginx
server {
    server_name tg.example.com;
    access_log off;                      # the bot token is part of the URL

    location / {
        allow 203.0.113.10;              # your bot server's IP
        deny all;
        proxy_pass https://api.telegram.org;
        proxy_ssl_server_name on;
        proxy_set_header Host api.telegram.org;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Check from the bot server: `curl -s https://tg.example.com/bot<TOKEN>/getMe; echo` → `{"ok":true,...}`.
</details>

The startup log shows whether Telegram is connected and which notifications are on.
The Garmin session is checked once a day, so an expired login is reported before you need it.
Telegram itself is checked every hour: if it's unreachable, the log says so in red, and notifications are queued and delivered once it's back.

## Good to know

- ✅ **Nothing is deleted or overwritten in Garmin** — only missing measurements are added (matched by time ±2 min).
- 📬 A processed e-mail is marked as read; the last `KEEP_EMAILS` exports of each type are kept, older ones deleted (every export contains the full history). If something fails, the e-mail stays **unread**; details are in the container logs.
- 📝 The log stays quiet: a startup summary (mailbox, Garmin account, latest data), then only uploaded measurements and errors.
- 🕗 PICOOC exports **weight** times in UTC+8 and **blood pressure** in local time — both are converted to real time.
- 🚫 **Metabolic age** and **muscle %** are not uploaded: Garmin web shows metabolic age as garbage, and PICOOC's muscle % is closer to lean mass than to skeletal muscle.
- ⚠️ Garmin access uses the unofficial [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) library. If Garmin changes its sign-in, the bot may stop working until the library is updated.

## Health Connect

Recent versions of the PICOOC app can write measurements to Android **[Health Connect](https://play.google.com/store/apps/details?id=com.google.android.apps.healthdata)**. **This project doesn't need it** — it works from the e-mail export.

- Health Connect is an on-device store: data stays on the phone, there is no cloud or server API. Only Android apps on the same phone can read it, so a server-side bot can't.
- Garmin Connect only *writes* to Health Connect and never reads from it, so it won't pick up PICOOC data from there.
- For fully automatic weight sync without the export button you'd need an Android app on the phone that reads Health Connect and uploads to Garmin, e.g. the open-source [Extra Health Garmin](https://github.com/zamotkin/extrahealthgarmin) (weight and body composition, no blood pressure). If you use it, don't sync weight through this bot as well.

## Run locally on Windows

No server? The same sync can be run by hand on exported files — see [`windows/`](windows/README.md).

## Tools

One-off scripts in [`tools/`](tools/) for fixing history in Garmin. They **delete data** — use with care.
Run them locally (see [`windows/`](windows/README.md) for the setup), they sign in with your own Garmin session.

| Script | Arguments | What it deletes |
|---|---|---|
| `tools/fix_garmin_weights.py` | weight export file, blood pressure export file | All Garmin weigh-ins on the days present in the weight export, and all blood pressure readings in the BP export's date range |
| `tools/fix_bp.py` | blood pressure export file | All Garmin blood pressure readings in the export's date range |

The arguments are paths to the files PICOOC sent by e-mail (save the attachments, e.g. to Downloads). File names depend on the app language; quote paths with spaces. Windows example from the repository root:

```bat
:: dry run — only print what would be deleted
.venv\Scripts\python.exe tools\fix_bp.py "%USERPROFILE%\Downloads\Blood pressure data file.csv"

:: delete weight and blood pressure
.venv\Scripts\python.exe tools\fix_garmin_weights.py "%USERPROFILE%\Downloads\Health data file.xlsx" "%USERPROFILE%\Downloads\Blood pressure data file.csv" --apply
```

Without `--apply` they only print what would be deleted. Afterwards run the sync again to re-upload clean data.
