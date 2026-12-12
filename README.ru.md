<div align="center">

# 🔄 picooc-garmin-sync

**Весы и тонометр PICOOC — в Garmin Connect.**
Одно нажатие в приложении PICOOC — и в Garmin Connect появляются взвешивания с весов и замеры давления с тонометра, с максимально полным набором данных, которые Garmin умеет хранить.

[![Docker image](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml/badge.svg)](https://github.com/Rykov7/picooc-garmin-sync/actions/workflows/docker.yml)
[![ghcr.io](https://img.shields.io/badge/ghcr.io-picooc--garmin--sync-2496ED?logo=docker&logoColor=white)](https://github.com/Rykov7/picooc-garmin-sync/pkgs/container/picooc-garmin-sync)
![Python](https://img.shields.io/badge/python-3.14-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) · **Русский**

</div>

---

## Содержание

- [Что это](#что-это)
- [Как синхронизировать](#как-синхронизировать)
- [Установка](#установка)
  - [Portainer](#portainer)
  - [Docker Compose](#docker-compose)
  - [Вход в Garmin](#вход-в-garmin)
- [Настройки](#настройки)
- [Уведомления](#уведомления)
- [Полезно знать](#полезно-знать)
- [Health Connect («Здоровье и спорт»)](#health-connect-здоровье-и-спорт)
- [Локальный запуск на Windows](#локальный-запуск-на-windows)
- [Инструменты](#инструменты)

## Что это

PICOOC не умеет синхронизироваться с Garmin, но умеет присылать выгрузку данных на почту.
Бот читает эти письма и загружает в Garmin Connect только те измерения, которых там ещё нет.

<p align="center">📱 приложение <b>PICOOC</b> → 📬 почта → 🤖 <b>picooc-garmin-sync</b> → ⌚ <b>Garmin Connect</b></p>

| | Что попадает в Garmin |
|---|---|
| ⚖️ **Вес** | вес, % жира, % воды, костная масса, висцеральный жир, BMR, ИМТ |
| 🩺 **Давление** | верхнее, нижнее, пульс |

## Как синхронизировать

<img src="docs/picooc-export-ru.gif" alt="Экспорт данных в PICOOC" width="260" align="right">

В приложении PICOOC:

1. Вкладка **Я** → **Настройки данных о здоровье**.
2. Нажмите **Данные состава тела** (вес) или **Данные артериального давления**.
3. Проверьте, что указана ваша почта, поставьте галочку **«Я согласен нести ответственность…»** и нажмите **Подтвердить**.

Всё. Через несколько минут новые измерения появятся в Garmin Connect.
Вес и давление выгружаются отдельно — повторите шаги для каждого, что нужно.

<br clear="right">

## Установка

Нужны сервер с Docker, почтовый ящик, на который приходят выгрузки PICOOC (почта аккаунта PICOOC, лучше отдельная), и аккаунт Garmin Connect.

### Portainer

1. **Stacks → Add stack → Web editor**, вставьте [`compose.yaml`](compose.yaml).
2. Заполните **Environment variables** (см. [Настройки](#настройки)).
3. **Deploy the stack**, затем [войдите в Garmin](#вход-в-garmin).

Обновление: **Pull and redeploy**.

### Docker Compose

```sh
curl -O https://raw.githubusercontent.com/Rykov7/picooc-garmin-sync/main/compose.yaml
cat > .env <<'EOF'
IMAP_USER=name@mail.ru
IMAP_PASSWORD=пароль-приложения
EOF
docker compose up -d
```

Обновление: `docker compose pull && docker compose up -d`.

### Вход в Garmin

Один раз после первого запуска:

```sh
docker exec -it picooc-sync picooc-garmin-login
```

(в Portainer: контейнер → **Console** → `/bin/sh` → `picooc-garmin-login`)

Введите email и пароль Garmin и код, который Garmin пришлёт на почту.
С первого раза код часто не приходит: нажмите **Enter** на пустой строке, чтобы запросить новый. Код можно запросить и в браузере, войдя на connect.garmin.com в приватной вкладке, — он тоже подойдёт.
Пароль не сохраняется — только токены сессии, в томе `garmin_tokens`. Они живут месяцами; когда истекут, снова выполните `picooc-garmin-login` — бот сам подхватит новую сессию.

## Настройки

| Переменная | Обязательна | Описание |
|---|:---:|---|
| `IMAP_USER` | ✅ | Ящик, на который приходят выгрузки |
| `IMAP_PASSWORD` | ✅ | Пароль приложения для этого ящика (не основной пароль) |
| `PICOOC_FROM` | | Отправитель писем PICOOC, по умолчанию `service_int@picooc.com` |
| `IMAP_HOST` | | IMAP-сервер, по умолчанию `imap.mail.ru` (`imap.gmail.com`, `imap.yandex.ru`, …) |
| `POLL_SECONDS` | | Как часто проверять почту, по умолчанию `300` |
| `TZ` | | Часовой пояс логов и времени давления, по умолчанию `Europe/Moscow`. Любое [название из базы tz](https://en.wikipedia.org/wiki/List_of_tz_database_time_zones#List) (скопируйте из колонки *TZ identifier*) |
| `KEEP_EMAILS` | | Сколько обработанных писем с выгрузками хранить для каждого типа (вес / давление), более старые удаляются. По умолчанию `10`, `0` — хранить все |

## Уведомления

Необязательные уведомления в Telegram от **вашего собственного** бота.

1. Создайте бота у [@BotFather](https://t.me/BotFather) (`/newbot`) и скопируйте токен.
2. Откройте своего бота в Telegram и отправьте ему `/start` — бот может писать только тем, кто его запустил.
3. Заполните переменные и передеплойте стек:

| Переменная | По умолчанию | Когда приходит |
|---|:---:|---|
| `TELEGRAM_BOT_TOKEN` | — | Токен бота от BotFather |
| `TELEGRAM_CHAT` | — | Ваш `@username` или числовой chat id |
| `TELEGRAM_API_URL` | `https://api.telegram.org` | Адрес Bot API. Укажите свой обратный прокси, если Telegram заблокирован на сервере (см. ниже) |
| `NOTIFY_GARMIN_AUTH` | `true` | Сессия Garmin истекла — в сообщении команда для повторного входа |
| `NOTIFY_ERRORS` | `true` | Почта недоступна или письмо с выгрузкой не удалось обработать |
| `NOTIFY_WEIGHT` | `false` | Загружены новые взвешивания (дата, вес, % жира) |
| `NOTIFY_BP` | `false` | Загружены новые замеры давления |
| `NOTIFY_STARTUP` | `false` | Бот запущен и Telegram доступен (напрямую или через прокси) — удобно, чтобы убедиться, что всё настроено |

<details>
<summary>Telegram заблокирован на сервере? Пустите его через другой</summary>

На сервере, откуда Telegram доступен, добавьте обратный прокси в nginx (затем `certbot --nginx -d tg.example.com`) и укажите `TELEGRAM_API_URL=https://tg.example.com`:

```nginx
server {
    server_name tg.example.com;
    access_log off;                      # токен бота — часть адреса

    location / {
        allow 203.0.113.10;              # IP сервера с ботом
        deny all;
        proxy_pass https://api.telegram.org;
        proxy_ssl_server_name on;
        proxy_set_header Host api.telegram.org;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
```

Проверка с сервера бота: `curl -s https://tg.example.com/bot<ТОКЕН>/getMe; echo` → `{"ok":true,...}`.
</details>

В стартовом логе видно, подключён ли Telegram и какие уведомления включены.
Сессия Garmin проверяется раз в сутки, так что о разлогине вы узнаете заранее.
Сам Telegram проверяется каждый час: если он недоступен, в логе появится красная строка, а уведомления встанут в очередь и придут, когда связь восстановится.

## Полезно знать

- ✅ **В Garmin ничего не удаляется и не перезаписывается** — добавляются только недостающие измерения (совпадение по времени ±2 мин).
- 📬 Обработанное письмо помечается прочитанным; хранятся последние `KEEP_EMAILS` выгрузок каждого типа, более старые удаляются (в каждой выгрузке вся история). При ошибке письмо остаётся **непрочитанным**, подробности — в логах контейнера.
- 📝 Лог не шумит: при старте — сводка (почта, аккаунт Garmin, последние данные), дальше только загруженные измерения и ошибки.
- 🕗 PICOOC выгружает время **веса** по UTC+8, а **давления** — по местному времени; оба переводятся в реальное.
- 🚫 **Метаболический возраст** и **% мышц** не загружаются: веб-версия Garmin показывает метаболический возраст мусорным числом, а «мышцы» PICOOC — это скорее безжировая масса, чем скелетные мышцы.
- ⚠️ Доступ к Garmin — через неофициальную библиотеку [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Если Garmin поменяет вход, бот может перестать работать до обновления библиотеки.

## Health Connect («Здоровье и спорт»)

Свежие версии приложения PICOOC умеют записывать измерения в Android **[Health Connect](https://play.google.com/store/apps/details?id=com.google.android.apps.healthdata)** (в русском интерфейсе — «Здоровье и спорт»). **Для этого проекта он не нужен** — синхронизация работает через выгрузку на почту.

- Health Connect — хранилище на самом телефоне: данные не уходят в облако, серверного API нет. Читать их могут только Android-приложения на том же телефоне, поэтому бот на сервере до них не дотянется.
- Garmin Connect в Health Connect только *пишет* и ничего оттуда не читает, так что данные PICOOC оттуда он сам не заберёт.
- Чтобы вес синхронизировался совсем без кнопки экспорта, нужно Android-приложение на телефоне, которое читает Health Connect и загружает в Garmin, например открытое [Extra Health Garmin](https://github.com/zamotkin/extrahealthgarmin) (вес и состав тела, без давления). Если пользуетесь им, не синхронизируйте вес ещё и через этого бота.

## Локальный запуск на Windows

Без сервера ту же синхронизацию можно запускать вручную на скачанных выгрузках — см. [`windows/`](windows/README.md).

## Инструменты

Разовые скрипты в [`tools/`](tools/) для исправления истории в Garmin. Они **удаляют данные** — запускайте осознанно.
Запускаются локально (настройка — в [`windows/`](windows/README.md)), входят в Garmin под вашей сессией.

| Скрипт | Аргументы | Что удаляет |
|---|---|---|
| `tools/fix_garmin_weights.py` | файл выгрузки веса, файл выгрузки давления | Все взвешивания в Garmin за дни из выгрузки веса и все замеры давления за период выгрузки давления |
| `tools/fix_bp.py` | файл выгрузки давления | Все замеры давления в Garmin за период выгрузки |

Аргументы — пути к файлам, которые PICOOC прислал на почту (сохраните вложения, например, в «Загрузки»). Названия файлов зависят от языка приложения (в русском, например, выгрузка веса называется `Файл_данных_о_здоровье.xlsx`); путь с пробелами берите в кавычки. Пример для Windows из корня репозитория:

```bat
:: только показать, что будет удалено
.venv\Scripts\python.exe tools\fix_bp.py "%USERPROFILE%\Downloads\Blood pressure data file.csv"

:: удалить вес и давление
.venv\Scripts\python.exe tools\fix_garmin_weights.py "%USERPROFILE%\Downloads\Health data file.xlsx" "%USERPROFILE%\Downloads\Blood pressure data file.csv" --apply
```

Без `--apply` только показывают, что удалили бы. После удаления снова запустите синхронизацию, чтобы загрузить чистые данные.
