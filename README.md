<div align="center">

# 🔄 picooc2garmin

**Your PICOOC scale and blood pressure monitor — in Garmin Connect.**
Export your data from the PICOOC app to e-mail, and within minutes your scale weigh-ins and blood pressure monitor readings show up in Garmin Connect with as much detail as Garmin can store. Weight and blood pressure are exported separately, but every export contains the full history, so you can do it as rarely as you like.

[![Docker image](https://github.com/Rykov7/picooc2garmin/actions/workflows/docker.yml/badge.svg)](https://github.com/Rykov7/picooc2garmin/actions/workflows/docker.yml)
[![ghcr.io](https://img.shields.io/badge/ghcr.io-picooc2garmin-2496ED?logo=docker&logoColor=white)](https://github.com/Rykov7/picooc2garmin/pkgs/container/picooc2garmin)
![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**English** · [Русский](docs/README.ru.md) · [中文](docs/README.zh-CN.md)

</div>

---

## Contents

- [What it does](#what-it-does)
- [What you need](#what-you-need)
- [How to sync](#how-to-sync)
- [Installation](#installation)
  - [Portainer](#portainer)
  - [Docker Compose](#docker-compose)
  - [Garmin sign-in](#garmin-sign-in)
- [Configuration](#configuration)
- [Notifications](#notifications)
  - [Telegram proxy](#telegram-proxy)
- [Good to know](#good-to-know)
- [Health Connect](#health-connect)
- [Run locally on Windows](#run-locally-on-windows)
- [Tools](#tools)

## What it does

PICOOC has no Garmin integration, but it can e-mail you an export of your data.
This bot reads those e-mails and uploads to Garmin Connect only the measurements that aren't there yet.

<p align="center">📱 <b>PICOOC</b> app → 📬 e-mail → 🤖 <b>picooc2garmin</b> → ⌚ <b>Garmin Connect</b></p>

| | Synced to Garmin |
|---|---|
| ⚖️ **Weight** | weight, body fat %, body water %, bone mass, BMI, visceral fat¹, lean mass as muscle mass¹ |
| 🩺 **Blood pressure** | systolic, diastolic, pulse |

¹ can be turned off, see [Good to know](#good-to-know)

## What you need

This is a server-side tool: the bot runs all the time and checks the mailbox by itself.

1. **A PICOOC scale or blood pressure monitor** and an account in the PICOOC app.
2. **A Garmin Connect account.**
3. **A server with Docker** that runs around the clock: a VPS or a home server. The image is built for amd64 and arm64. No inbound ports or domain are needed — the bot only makes outgoing connections to the mailbox, Garmin and Telegram.
4. **A mailbox with IMAP access** and an app password. It has to be the e-mail of your PICOOC account — that's where the exports go. A dedicated mailbox is best: the bot marks PICOOC e-mails as read and deletes old exports.
5. **A Telegram bot** — optional, for [notifications](#notifications).

No server? The same sync can be run by hand on a computer — see [Run locally on Windows](#run-locally-on-windows).

## How to sync

<img src="docs/picooc-export.gif" alt="PICOOC export walkthrough" width="260" align="right">

In the PICOOC app:

1. Open the **Me** tab → **Health Data Settings**.
2. Tap **Body Data** (weight) or **Blood Pressure Data**.
3. Check that your e-mail is shown, tick the **responsibility agreement** box and tap **Confirm**.

That's it. Within a few minutes the new measurements appear in Garmin Connect.
Weight and blood pressure are exported separately — repeat the steps for each one you need.

<br clear="right">

### How often to export

As often as you like — there is no schedule to keep. Every export contains the full history, so skipping one loses nothing: the next one catches up.

That's the difference from typing data into Garmin by hand, where every single record means opening the app and filling in the form again. Here it is one export, whether it covers one new weigh-in or several years of history.

If you want a rule of thumb:

- 🩺 **Blood pressure** — about **once a month** is enough. Garmin doesn't use it in any analytics; it's just a log.
- ⚖️ **Weight** — once a month, or after a noticeable change, so the Garmin chart and body fat % (used for Fitness Age) stay current.

## Installation

### Portainer

**Recommended setup:** with polling on, Portainer updates the bot by itself on every new commit. These steps are for Portainer 2.45 Community Edition — everything below works in the free version.

**1. Source (once).** You can't type the repository URL straight into the stack — create a source first:

1. **Stacks → Add stack → Repository → Create new source**.
2. **Source name**: `picooc2garmin`.
3. **Repository URL**: `https://github.com/Rykov7/picooc2garmin`.
4. **Authentication** — turn it off (it's on by default, and the repository is public). Leave **Skip TLS verification** alone.
5. **Enable polling** — turn it on and set a **Fetch interval**, e.g. `1h` (format: `300s`, `5m`, `1h30m`, `7d`). Portainer will then keep the stack up to date by itself.
6. Click **Continue** in the bottom right corner, then **Create** on the **Access control** step. The source shows up in **GitOps Sources** as **Healthy**.

**2. Stack.**

1. **Stacks → Add stack → Repository**, pick `picooc2garmin` as the **Source**.
2. **Repository reference**: `refs/heads/main`, **Compose path**: `compose.yaml`. No webhook needed.
3. **Environment variables → Advanced mode**: paste the contents of [`.env.example`](.env.example) — every variable gets its default. Fill in `IMAP_USER` and `IMAP_PASSWORD` (see [Configuration](#configuration)); delete the lines you don't need.
4. **Deploy the stack**, then [sign in to Garmin](#garmin-sign-in).

**Updates.** With polling on, Portainer notices a new commit and redeploys the stack, and `pull_policy: always` in `compose.yaml` makes it pull the fresh image — Portainer's paid *Re-pull image* option isn't needed. By hand: **Pull and redeploy**.

- Deleting a stack keeps its volumes (checked), so the Garmin session survives. A new stack with the **same name** picks up the old `<stack>_garmin_tokens` volume — no need to sign in again.
- After renaming or migrating a stack, Portainer may show it as **Inactive**, with Start failing because the stack is "already running". Restarting Portainer doesn't help; **Pull and redeploy** does.

If Portainer can't reach GitHub, pick **Web editor** instead of **Repository** and paste [`compose.yaml`](compose.yaml).

### Docker Compose

```sh
curl -O https://raw.githubusercontent.com/Rykov7/picooc2garmin/main/compose.yaml
curl -o .env https://raw.githubusercontent.com/Rykov7/picooc2garmin/main/.env.example
nano .env   # fill in IMAP_USER and IMAP_PASSWORD
docker compose up -d
```

To update: `docker compose pull && docker compose up -d`.

### Garmin sign-in

Once, after the first start:

```sh
docker exec -it picooc2garmin signin
```

(in Portainer: container → **Console** → `/bin/sh` → `signin`)

Enter your Garmin e-mail, password and the code Garmin e-mails you.
The code often doesn't arrive the first time: press **Enter** on an empty line to request a new one. You can also request it by signing in at connect.garmin.com in a private browser tab — that code works here too.
The password is not stored — only the session tokens, in the `garmin_tokens` volume. If the session stops working, the bot tells you; run `signin` again — the bot picks up the new session by itself.

## Configuration

| Variable | Required | Description |
|---|:---:|---|
| `IMAP_USER` | ✅ | Mailbox that receives the exports |
| `IMAP_PASSWORD` | ✅ | App password for that mailbox (not the main password) |
| `PICOOC_FROM` | | Sender of the PICOOC e-mails, default `service_int@picooc.com`. Several addresses: separate with commas |
| `IMAP_HOST` | | IMAP server (TLS, port 993; the server certificate is verified), default `imap.mail.ru` (`imap.gmail.com`, `imap.yandex.ru`, …) |
| `POLL_SECONDS` | | Mailbox check interval in seconds, default `300` |
| `TZ` | | Time zone for logs and blood pressure times, default `Europe/Moscow`. Any [tz database name](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones#List) (copy from the *TZ identifier* column) |
| `UPLOAD_LEAN_MASS` | | Upload lean body mass into Garmin's "Skeletal Muscle Mass", default `true`. Why this field isn't quite right — see [Good to know](#good-to-know) |
| `UPLOAD_VISCERAL_FAT` | | Upload visceral fat (on PICOOC's scale, not Garmin's), default `true` |
| `KEEP_EMAILS` | | Processed export e-mails kept per type (weight / blood pressure), older ones are deleted. Default `10`, `0` keeps all |

## Notifications

Optional Telegram alerts from **your own** bot.

1. Create a bot with [@BotFather](https://t.me/BotFather) (`/newbot`) and copy its token.
2. Open your bot in Telegram and send it `/start` — bots can only message people who have started them.
3. Set the variables and redeploy:

| Variable | Default | Description |
|---|:---:|---|
| `TELEGRAM_BOT_TOKEN` | — | Bot token from BotFather |
| `TELEGRAM_CHAT` | — | Your `@username` or numeric chat id |
| `TELEGRAM_API_URL` | `api.telegram.org` | Bot API domain (`https://` is added automatically; plain `http://` is refused so the token never travels unencrypted). Set it to your own reverse proxy if Telegram can't be reached from the server — see [Telegram proxy](#telegram-proxy) |
| `NOTIFY_GARMIN_AUTH` | `true` | Garmin session expired — the message contains the command to sign in again |
| `NOTIFY_ERRORS` | `true` | Mailbox unavailable, or an export e-mail couldn't be processed |
| `NOTIFY_WEIGHT` | `false` | New weigh-ins were uploaded (date, weight, body fat) |
| `NOTIFY_BP` | `false` | New blood pressure readings were uploaded |
| `NOTIFY_STARTUP` | `false` | Every start: version (commit and date), mailbox, Garmin and Telegram status, poll interval, enabled notifications |
| `NOTIFY_UPDATE` | `true` | The bot started on a **new version** (e.g. after a nightly dependency update): old → new version, the change, and the same status summary |

The startup log shows whether Telegram is connected and which notifications are on.
The Garmin session is checked once a day, so an expired login is reported before you need it.
Telegram itself is checked every hour: if it's unreachable, the log says so in red, and notifications are queued and delivered once it's back.

### Telegram proxy

Needed when Telegram can't be reached from the server the bot runs on (this happens on servers in Russia, for example). The bot then logs in red that notifications aren't being delivered.

**Check.** On the bot server:

```sh
curl -s -m 10 https://api.telegram.org/bot<TOKEN>/getMe; echo
```

If you get `{"ok":true,...}`, Telegram is reachable and you don't need a proxy. If the command prints nothing or fails, you do.

**What you need.** A second server where the same command returns `{"ok":true,...}`, with nginx and certbot installed, and a domain or subdomain pointing to it (`tg.example.com` below).

**Set it up.** On the second server:

1. Add this block to the nginx configuration, with your own domain and the bot server's IP:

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

2. Check the configuration and get a certificate — certbot adds HTTPS to the block by itself:

   ```sh
   nginx -t && systemctl reload nginx
   certbot --nginx -d tg.example.com
   ```

3. On the bot server, check that the proxy answers:

   ```sh
   curl -s -m 10 https://tg.example.com/bot<TOKEN>/getMe; echo
   ```

   You should get `{"ok":true,...}`.

4. Set `TELEGRAM_API_URL=tg.example.com` for the bot and redeploy the stack. In the startup summary in the log, the Telegram line turns green and says it goes through tg.example.com.

**Why these lines.** The bot token is part of the request URL, so request logging is off (`access_log off`) — otherwise the token would end up in nginx logs. `allow` / `deny all` let only your bot server use the proxy; without them anyone could.

## Good to know

- ✅ **Nothing is deleted or overwritten in Garmin** — only missing measurements are added (matched by time ±2 min).
- 🗑️ **Deletions aren't synced.** If you delete a wrong measurement in PICOOC, it stays in Garmin. And if you delete it only in Garmin, the bot uploads it again with the next export — to the bot it's a missing measurement. To get rid of an entry:
  1. delete it in the PICOOC app;
  2. delete it in Garmin Connect by hand — open the weigh-in or blood pressure reading (on the web: *Health Stats → Weight* or *Blood Pressure*) and delete it.

  The scripts in [Tools](#tools) don't fit this: they delete everything in the export's date range, not a single entry.
- 📬 A processed e-mail is marked as read; the last `KEEP_EMAILS` exports of each type are kept, older ones deleted (every export contains the full history). If something fails, the e-mail stays **unread**; details are in the container logs. The bot retries it by itself once an hour, or right after a new sign-in if the Garmin session was the problem. The same error is reported only once.
- 🔐 **The bot trusts the sender address, and that can be forged.** Anyone who knows your mailbox address can send an e-mail "from PICOOC" with made-up measurements, and they will be uploaded to Garmin. Existing entries can't be deleted or changed this way. One more reason to use a dedicated mailbox for the exports and not publish its address.
- 📝 The log stays quiet: a startup summary (mailbox, Garmin account, latest data), then only uploaded measurements and errors.
- 🕗 PICOOC exports **weight** times in UTC+8 and **blood pressure** in local time — both are converted to real time.
- 📱 **Visceral fat shows only on Garmin Connect web**, not in the mobile app. The app shows only what Garmin's own scales measure. Index S2 doesn't measure visceral fat, so the app has no screen for it, even though Garmin stores the value and the web shows it. Garmin's own scales send six metrics: weight, BMI, body fat %, skeletal muscle mass, bone mass and body water %. Visceral fat on top of that comes only from this bot.

  <details>
  <summary>Where Garmin's visceral fat comes from, and why the scales differ</summary>

  - The field dates back to the **Tanita BC-1000** scale (around 2010). It sent data over ANT+ to Forerunner watches and on to Garmin Connect: weight, body fat and water were shown on the watch, and six more metrics — visceral fat, muscle mass, metabolic age and others — were stored in Garmin Connect. That's why Garmin's data format has fields its own Index scales don't measure.
  - **The visceral fat scale is Tanita's:** 1 to 59, with 1–12 healthy and above 12 excessive. PICOOC uses its own scale: judging by the app, up to 6 is normal, 7–10 "needs attention", 11 and up "requires special attention". The same number can mean different things in Garmin and in PICOOC: by PICOOC's standards 7–9 is already worth watching, by Tanita's it's still healthy. The bot passes PICOOC's number as is, with no conversion — nobody has published an exact mapping between the scales. Other manufacturers have yet other scales — Withings, for example, uses 0 to 20.
  - **"Muscle mass" has also changed meaning.** For Tanita it was total muscle mass including the water in muscles, close to lean body mass. Garmin Index S2 writes skeletal muscle into the same field. There's no single "right" value for this field, so by default the bot follows the Tanita and PICOOC tradition (lean body mass), and with `UPLOAD_LEAN_MASS=false` it leaves the field empty.
  - **Chart jumps when you switch scales are normal.** Every manufacturer calculates body composition with its own formula, so on the day you switch, the fat, water, bone and visceral fat charts will shift. That's not an error but a change of method, like in any statistics after the counting method changes. Compare trends within one period rather than absolute numbers before and after.

  </details>
- 🫀 **Visceral fat is on PICOOC's scale, not Garmin's** (`UPLOAD_VISCERAL_FAT`, on by default). Garmin's help describes Tanita's scale (1–59, 1–12 healthy), but the field holds PICOOC's index — those explanations don't apply to it. Use PICOOC's ratings:

  | PICOOC index | Rating in the PICOOC app |
  |---|---|
  | up to 6 | normal |
  | 7–10 | needs attention |
  | 11 and up | requires special attention |

  PICOOC doesn't publish these thresholds — they come from the app's ratings on weigh-ins from 2020–2026, and the boundary between 10 and 11 isn't confirmed. If the field only confuses you in Garmin, turn it off: `UPLOAD_VISCERAL_FAT=false`.
- 💪 **Garmin's "Skeletal Muscle Mass" gets lean body mass** (`UPLOAD_LEAN_MASS`, on by default). Lean mass = weight − fat, the same number PICOOC itself writes to Health Connect.
  - *How the two differ.*
    - **Skeletal muscle** is only the muscles attached to bones — the ones you move with and grow by training. The heart and the smooth muscle of organs aren't included. Typically 35–45% of body weight for men, less for women.
    - **Lean (fat-free) mass** is everything except fat: skeletal muscle, the heart and other organs, bones, blood and tissue water. Typically 70–85% of body weight.

    At 75.7 kg and 22% fat, lean mass is 59.0 kg, while PICOOC puts the same person's skeletal muscle at about 32.7 kg.
  - *The field's meaning in Garmin has changed.* In the days of Tanita scales (ANT+, around 2010) it held Tanita's "muscle mass", a value close to lean mass — for example 57.7 kg at 64.8 kg body weight. Today's Garmin Index S2 writes skeletal muscle there and labels the field "Skeletal Muscle Mass", about 38% of body weight.
  - *Why we upload it anyway.* The PICOOC export has no skeletal muscle, and Garmin has no other muscle field. Other tools do the same — Extra Health Garmin, for example, puts Health Connect lean mass here. And most importantly, the chart shows the trend: whether lean mass is growing or going.
  - *What to keep in mind.* Compare the trend, not the absolute number against skeletal muscle norms. If you switch to a scale that measures real skeletal muscle, the chart drops by almost half — a change of quantity, not lost muscle. Want the field "clean"? Set `UPLOAD_LEAN_MASS=false`.

  <details>
  <summary>Why we don't calculate skeletal muscle ourselves</summary>

  We tried to derive it from the export columns and compared the result with the app on 9 weigh-ins from 2020–2026 (one man):

  - The export's "Muscles %" is exactly water % + protein %, with no exceptions. So PICOOC derives its metrics from each other.
  - Skeletal muscle is best explained by body water, bone mass and age. Even so, the result is off from the app by up to ~0.15 percentage points (≈0.1 kg). Without age, the formula was off by 0.5 points on weigh-ins from five years earlier.
  - PICOOC's calculation almost certainly uses height, sex and exact age. A formula fitted to one person can't be checked for women, children or people of a different build.

  So the idea is shelved: an empty field is better than a number we can't stand behind. One thing is certain: skeletal muscle is far less than lean body mass (about 33 kg versus 59 kg in the example above).

  </details>
- 🚫 **Metabolic age** is not uploaded: Garmin web shows it as a garbage number.
- 🚫 **BMR (basal metabolic rate)** is not uploaded. PICOOC calculates it, and Garmin's upload format accepts the field, but doesn't keep it. We checked: we uploaded weigh-ins with BMR and read them back from Garmin — there's no BMR field at all, neither on the web nor in the app. Garmin silently drops the value, so sending it is pointless.
- ⚠️ Garmin access uses the unofficial [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) library. If Garmin changes its sign-in, the bot may stop working until the library is updated — it reports that in the log and, if enabled, in Telegram. Dependencies, this library included, are checked for updates every night and upgraded automatically only if the tests pass. The fix ships as a new image: with the [recommended Portainer setup](#portainer) every installation updates itself, nothing to do on your side.

## Health Connect

Recent versions of the PICOOC app can write measurements to Android **[Health Connect](https://play.google.com/store/apps/details?id=com.google.android.apps.healthdata)**. **This project doesn't need it** — it works from the e-mail export.

- Health Connect is an on-device store: data stays on the phone, there is no cloud or server API. Only Android apps on the same phone can read it, so a server-side bot can't.
- Health Connect needs Android 9 or later with Google services. On Android 14 and later it's built into the system and opened from Settings; on older versions it's a separate app with no window of its own, and cloud backups exist only from Android 14. On phones without Google services (Huawei with HarmonyOS or microG, for example) it's limited or doesn't open at all.
- Garmin Connect only *writes* to Health Connect and never reads from it, so it won't pick up PICOOC data from there.
- For fully automatic weight sync without the export button you'd need an Android app on the phone that reads Health Connect and uploads to Garmin, e.g. the open-source [Extra Health Garmin](https://github.com/zamotkin/extrahealthgarmin) (blood pressure too). If you use both, don't sync the same data through each, or you'll get duplicates.

### Compared to Extra Health Garmin and manual entry

| | picooc2garmin | Extra Health Garmin | Manual entry in Garmin |
|---|---|---|---|
| Phone not involved in the sync | ✅ only the PICOOC app itself is needed | ❌ the app runs constantly in the background | ✅ can be entered on the web |
| Doesn't use phone battery, RAM and CPU | ✅ | ❌ | ✅ |
| Phones without Google services and Android below 9 | ✅ works wherever the PICOOC app works | ❌ Health Connect needs Android 9+ and Google services | ✅ |
| Speed | ✅ under 5 min after an export | ❌ about every 3 hours, or a manual button | ✅ right after entry |
| No action needed from you | ❌ export from PICOOC | ✅ | ❌ every weigh-in typed by hand |
| No typing mistakes | ✅ | ✅ | ❌ easy to mistype |
| Weight | ✅ | ✅ | ✅ |
| Body fat % | ✅ | ✅ | ❌ |
| Lean mass (in the muscle mass field) | ✅ | ✅ | ❌ |
| Fields that don't match Garmin's meaning can be turned off | ✅ `UPLOAD_LEAN_MASS`, `UPLOAD_VISCERAL_FAT` | ✅ via Health Connect permissions | — |
| BMI | ✅ | ✅ | ❌ |
| Bone mass | ✅ | ❌ | ❌ |
| Body water % | ✅ | ❌ | ❌ |
| Visceral fat | ✅ | ❌ | ❌ |
| Blood pressure | ✅ | ✅ | ✅ |
| Error alerts (incl. Garmin sign-in lost) | ✅ Telegram | ✅ on the phone | — |
| New data notifications | ✅ Telegram | ❌ | ❌ |
| Other scales and monitors | ❌ PICOOC only | ✅ | ✅ |
| Automatic updates | ✅ via Portainer ([recommended setup](#portainer)) | ❌ by hand, download each new version from GitHub | — |
| No infrastructure of your own | ❌ needs a server and a mailbox | ❌ needs a phone with Android 9+ and Google services | ✅ |

Automatic updates matter most when something breaks on Garmin's side. Garmin has no open API for uploading weight, so both tools sign in to Garmin Connect the same unofficial way — the way the [python-garminconnect](https://github.com/cyberjunky/python-garminconnect) library does it (Extra Health Garmin reimplements the same protocol in Kotlin). If Garmin changes its sign-in, both break. Then the difference is:

- **picooc2garmin** uses the library itself: we pick up the fix from its large community, release a new image, and with the Portainer setup it reaches every user by itself.
- **Extra Health Garmin** has to port the fix to Kotlin on its own, and every user has to notice the failure, figure out what happened and download the new version from GitHub by hand.

Manual entry looks the simplest, but it actually takes the most steps: open Garmin Connect, find weight, type the number, date and time — after every single weigh-in. A PICOOC export is a few taps once a month, and it carries over the whole history with no typos.

Extra Health Garmin only gets what PICOOC writes to Health Connect, and for body composition that's just weight, body fat % and lean mass. Both tools put lean mass into Garmin's muscle mass field (why — see [Good to know](#good-to-know)).

If you want to keep your phone free of background work a server can do, this bot is the lighter choice for the phone.

## Run locally on Windows

No server? The same sync can be run by hand on exported files — see [`windows/`](windows/README.md).

## Tools

The `delete-weight` and `delete-bp` commands are for redoing history in Garmin — for example, re-uploading it after a new field was added. They **delete data** — use with care. The bot itself never deletes anything from Garmin; these commands only run when you start them.

The commands are already in the container and work from any directory. In Portainer: container → **Console** → `/bin/sh`. From the server: `docker exec -it picooc2garmin delete-weight`.

| Command | What it deletes |
|---|---|
| `delete-weight` | **All** Garmin weigh-ins from the first to the last date of the weight export |
| `delete-bp` | **All** Garmin blood pressure readings from the first to the last date of the blood pressure export |

Re-upload all weight data:

```sh
delete-weight                      # 1. show what would be deleted
delete-weight --apply --reupload   # 2. delete and ask the bot to upload everything again
```

- **Where the period comes from.** You don't pass a file: the command finds the newest PICOOC e-mail with the right export in the mailbox (read ones included) and takes the period from it. Every PICOOC export contains the full history, so it covers all years. If there's no such e-mail, export from the app first.
- **Without `--apply`** the command only shows what it would delete.
- **`--reupload`** marks that e-mail unread after the deletion, and the bot uploads everything from it on its next mailbox check. Without this flag the data stays deleted until you export again.
- **Everything** in the period is deleted: the bot's entries, **manual entries** and readings from other devices. If you used to type in your weight by hand, that goes too.
- Deleting six years of history takes about 20 minutes. **Don't export from PICOOC while the command is running:** the bot handles each e-mail once and would restore only the days already deleted, and the command would then delete the rest. If that happened, export once more after the deletion finishes — the bot uploads what's missing, without duplicates.
- When switching to another scale, there's nothing to delete: new measurements simply continue the history.

Without a server, on Windows (setup in [`windows/`](windows/README.md)), the same commands take an export file:

```bat
.venv\Scripts\delete-weight.exe "%USERPROFILE%\Downloads\Health data file.xlsx" --apply
windows\upload.bat "%USERPROFILE%\Downloads\Health data file.xlsx"
```
