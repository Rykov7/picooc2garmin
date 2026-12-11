<div align="center">

# ⚖️ picooc-garmin-sync

**Весы и тонометр Picooc — в Garmin Connect.**
Одно нажатие в приложении Picooc, и данные появляются в Garmin так, будто у вас весы Garmin Index.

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
- [Полезно знать](#полезно-знать)
- [Локальный запуск на Windows](#локальный-запуск-на-windows)

## Что это

Picooc не умеет синхронизироваться с Garmin, но умеет присылать выгрузку данных на почту.
Бот читает эти письма и загружает в Garmin Connect только те измерения, которых там ещё нет.

```mermaid
flowchart LR
    A["📱 Приложение Picooc<br/>Экспорт"] -- письмо --> B["📬 Почта"]
    B -- IMAP --> C["🤖 picooc-garmin-sync"]
    C -- только новые измерения --> D["⌚ Garmin Connect"]
```

| | Что попадает в Garmin |
|---|---|
| ⚖️ **Вес** | вес, % жира, % воды, костная масса, висцеральный жир, BMR, ИМТ |
| 🩺 **Давление** | верхнее, нижнее, пульс |

## Как синхронизировать

<img src="docs/picooc-export-ru.gif" alt="Экспорт данных в Picooc" width="260" align="right">

В приложении Picooc:

1. Вкладка **Я** → **Настройки данных о здоровье**.
2. Нажмите **Данные состава тела** (вес) или **Данные артериального давления**.
3. Проверьте, что указана ваша почта, поставьте галочку **«Я согласен нести ответственность…»** и нажмите **Подтвердить**.

Всё. Через несколько минут новые измерения появятся в Garmin Connect.
Вес и давление выгружаются отдельно — повторите шаги для каждого, что нужно.

<br clear="right">

## Установка

Нужны сервер с Docker, почтовый ящик, на который приходят выгрузки Picooc (почта аккаунта Picooc, лучше отдельная), и аккаунт Garmin Connect.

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
Пароль не сохраняется — только токены сессии, в томе `garmin_tokens`. Они живут месяцами; когда истекут, снова выполните `picooc-garmin-login` и перезапустите контейнер.

## Настройки

| Переменная | Обязательна | Описание |
|---|:---:|---|
| `IMAP_USER` | ✅ | Ящик, на который приходят выгрузки |
| `IMAP_PASSWORD` | ✅ | Пароль приложения для этого ящика (не основной пароль) |
| `PICOOC_FROM` | | Отправитель писем Picooc, по умолчанию `service_int@picooc.com` |
| `IMAP_HOST` | | IMAP-сервер, по умолчанию `imap.mail.ru` (`imap.gmail.com`, `imap.yandex.ru`, …) |
| `POLL_SECONDS` | | Как часто проверять почту, по умолчанию `300` |
| `TZ` | | Часовой пояс логов и времени давления, по умолчанию `Europe/Moscow` |

## Полезно знать

- ✅ **Ничего не удаляется и не перезаписывается** — добавляются только недостающие измерения (совпадение по времени ±2 мин).
- 📬 Обработанное письмо помечается прочитанным. При ошибке остаётся **непрочитанным**, подробности — в логах контейнера.
- 📝 Лог не шумит: при старте — сводка (почта, аккаунт Garmin, последние данные), дальше только загруженные измерения и ошибки.
- 🕗 Picooc выгружает время **веса** по UTC+8, а **давления** — по местному времени; оба переводятся в реальное.
- 🚫 **Метаболический возраст** и **% мышц** не загружаются: веб-версия Garmin показывает метаболический возраст мусорным числом, а «мышцы» Picooc — это скорее безжировая масса, чем скелетные мышцы.
- ⚠️ Доступ к Garmin — через неофициальную библиотеку [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Если Garmin поменяет вход, бот может перестать работать до обновления библиотеки.

## Локальный запуск на Windows

Без сервера ту же синхронизацию можно запускать вручную на скачанных выгрузках — см. [`windows/`](windows/README.md).

<sub>В `tools/` — разовые скрипты для первичного импорта истории. Они **удаляют** данные — прочитайте перед запуском.</sub>
