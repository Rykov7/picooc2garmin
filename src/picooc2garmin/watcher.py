"""picooc2garmin — следит за почтовым ящиком и прогоняет выгрузки PICOOC через синхронизацию.

Переменные окружения:
  IMAP_USER, IMAP_PASSWORD  — ящик и пароль для внешнего приложения
  PICOOC_FROM               — отправитель(и) PICOOC через запятую, по умолчанию service_int@picooc.com
  IMAP_HOST                 — по умолчанию imap.mail.ru
  POLL_SECONDS              — период опроса, по умолчанию 300
  TZ                        — часовой пояс логов, по умолчанию Europe/Moscow
  GARMIN_TOKENS             — папка с токенами Garmin (по умолчанию /tokens)
  KEEP_EMAILS               — сколько последних писем каждого типа хранить (по умолчанию 10, 0 — все)
  NO_COLOR                  — если задана, логи без цвета
  TELEGRAM_*, NOTIFY_*      — уведомления, см. notify.py

Берутся только непрочитанные письма от PICOOC_FROM. Успешно обработанное письмо
помечается прочитанным. Из обработанных писем хранятся последние KEEP_EMAILS каждого
типа (вес/давление), более старые удаляются — выгрузка PICOOC всегда содержит всю историю.
Если синхронизация не удалась, письмо остаётся непрочитанным и повторно пробуется
раз в час, а при разлогине Garmin — сразу после нового входа.
"""
import contextlib
import datetime as dt
import email
import imaplib
import os
import pathlib
import signal
import ssl
import sys
import tempfile
import time
from email.header import decode_header, make_header
from email.utils import parseaddr
from zoneinfo import ZoneInfo

from . import __version__, notify
from .env import VERSION_FILE, state_dir
from .garmin import connect
from .prompt import clean
from .sync import LABEL, describe, load_exports, local, plan, upload

HOST = os.environ.get("IMAP_HOST", "imap.mail.ru")
USER = os.environ["IMAP_USER"]
PASSWORD = os.environ["IMAP_PASSWORD"]
DEFAULT_FROM = "service_int@picooc.com"   # с этого адреса PICOOC присылает выгрузки
ALLOWED = [a.strip().lower() for a in (os.environ.get("PICOOC_FROM") or DEFAULT_FROM).split(",") if a.strip()]
POLL = int(os.environ.get("POLL_SECONDS") or 300)
TZ_NAME = os.environ.get("TZ") or "Europe/Moscow"
TZ = ZoneInfo(TZ_NAME)
VERSION = (os.environ.get("APP_VERSION") or __version__)[:7]
COMMIT_DATE = os.environ.get("APP_DATE") or ""      # ISO-дата коммита, из CI
COMMIT_MSG = os.environ.get("APP_COMMIT") or ""     # первая строка сообщения коммита
STATE_FILE = state_dir() / VERSION_FILE
KEEP = int(os.environ.get("KEEP_EMAILS") or 10)
GARMIN_CHECK_EVERY = dt.timedelta(hours=24)
IMAP_TIMEOUT = 60                 # секунд; без таймаута зависшее соединение остановило бы бота навсегда
MAX_ATTACHMENT_BYTES = 10 * 2**20  # настоящая выгрузка — десятки килобайт
LOGIN_CMD = "docker exec -it picooc2garmin signin"
RETRY_EVERY = dt.timedelta(hours=1)
FAILED = {}      # UID письма с ошибкой → (когда пробовали, текст ошибки); повтор раз в RETRY_EVERY

# ---------- оформление ----------
COLOR = not os.environ.get("NO_COLOR")
def c(code, s):
    return f"\033[{code}m{s}\033[0m" if COLOR else str(s)
teal  = lambda s: c("1;36", s)
blue  = lambda s: c("1;34", s)
gray  = lambda s: c("90", s)
green = lambda s: c("32", s)
red   = lambda s: c("1;31", s)
yell  = lambda s: c("33", s)
bold  = lambda s: c("1", s)
# «×» из Latin-1 есть в любом шрифте; «✗» в некоторых просмотрщиках логов рисуется запасным шрифтом без цвета
OK, FAIL, WARN = green("✓"), red("×"), yell("!")

LOGO = [  # «PICOOC 2 Garmin», шрифт figlet small
    (" ___ _                 ", "  ___  ", "  ___                _      "),
    ("| _ (_)__ ___  ___  __ ", " |_  ) ", " / __|__ _ _ _ _ __ (_)_ _  "),
    ("|  _/ / _/ _ \\/ _ \\/ _|", "  / /  ", "| (_ / _` | '_| '  \\| | ' \\ "),
    ("|_| |_\\__\\___/\\___/\\__|", " /___| ", " \\___\\__,_|_| |_|_|_|_|_||_|"),
]


def now():
    return dt.datetime.now(TZ)


def log(*a):
    print(gray(now().strftime("%d.%m.%Y %H:%M:%S")), *a, flush=True)


def fmt_local(ts):
    return ts.astimezone(TZ).strftime("%d.%m.%Y %H:%M")


def version_text():
    """«abc1234 от 12.12.2026 03:20» — коммит и его дата в местном времени."""
    try:
        when = fmt_local(dt.datetime.fromisoformat(COMMIT_DATE)) if COMMIT_DATE else ""
    except ValueError:
        when = ""
    return f"{VERSION} от {when}" if when else VERSION


def previous_version():
    """Версия при прошлом запуске (хранится в томе с токенами) и запись текущей."""
    try:
        prev = STATE_FILE.read_text().strip() or None
    except OSError:
        prev = None
    try:
        STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        STATE_FILE.write_text(VERSION)
    except OSError:
        pass
    return prev


def poll_text():
    return f"каждые {POLL // 60} мин" if POLL % 60 == 0 else f"каждые {POLL} с"


# ---------- проверки при старте ----------
STATUS = {}   # результаты проверок баннера: {'mail'|'garmin': (ok, текст)}


def check_mail():
    try:
        with mailbox(readonly=True) as imap:
            _, data = imap.search(None, *criteria())
            total = len(data[0].split())
            _, data = imap.search(None, *criteria("UNSEEN"))
            unseen = len(data[0].split())
        STATUS["mail"] = (True, "вход выполнен")
        return [f"{OK} {green('вход выполнен')}, писем от PICOOC: {bold(total)}, новых: {bold(unseen)}"]
    except Exception as e:
        STATUS["mail"] = (False, f"{type(e).__name__}: {e}")
        return [f"{FAIL} {red('вход не выполнен')}", red(f"{type(e).__name__}: {e}"),
                yell("проверьте IMAP_USER, IMAP_PASSWORD (пароль для внешнего приложения) и IMAP_HOST")]


def check_garmin():
    """Возвращает строки про аккаунт и последние данные в Garmin."""
    try:
        api = garmin(quiet=True)
    except Exception as e:
        STATUS["garmin"] = (False, f"{type(e).__name__}: {e}")
        return [f"{FAIL} {red('вход не выполнен')}",
                red(f"{type(e).__name__}: {e}"),
                yell(f"выполните: {LOGIN_CMD}")]

    name = api.get_full_name() or "?"
    STATUS["garmin"] = (True, name)
    lines = [f"{OK} {green('вход выполнен')}: {bold(name)}"]

    # последний вес
    try:
        w = api.get_latest_weight() or {}
        grams = w.get("weight")
        ts = w.get("timestampGMT") or w.get("date")
        if grams:
            kg = grams / 1000 if grams > 1000 else grams
            when = fmt_local(dt.datetime.fromtimestamp(ts / 1000, dt.timezone.utc)) if ts else "?"
            fat = f", жир {w['bodyFat']}%" if w.get("bodyFat") else ""
            lines.append(f"последний вес: {bold(f'{kg:.1f} кг')}{fat}  {gray(when)}")
        else:
            lines.append(gray("последний вес: нет данных"))
    except Exception as e:
        lines.append(gray(f"последний вес: не удалось получить ({e})"))

    # последнее давление (за полгода)
    try:
        end = now().date()
        last = None
        for i in range(2):
            e_ = end - dt.timedelta(days=90 * i)
            s_ = e_ - dt.timedelta(days=89)
            data = api.get_blood_pressure(s_.isoformat(), e_.isoformat()) or {}
            for summ in data.get("measurementSummaries") or []:
                for m in summ.get("measurements") or []:
                    t = m.get("measurementTimestampLocal") or ""
                    if t and (last is None or t > last["measurementTimestampLocal"]):
                        last = m
            if last:
                break
        if last:
            when = dt.datetime.fromisoformat(last["measurementTimestampLocal"][:19]).strftime("%d.%m.%Y %H:%M")
            bp = f"{last.get('systolic')}/{last.get('diastolic')}"
            lines.append(f"последнее давление: {bold(bp)}, пульс {last.get('pulse', '?')}  {gray(when)}")
        else:
            lines.append(gray("последнее давление: нет за полгода"))
    except Exception as e:
        lines.append(gray(f"последнее давление: не удалось получить ({e})"))
    return lines


def gap():
    """Пустая строка баннера. Пробел, а не пустота: просмотрщики логов (Portainer) схлопывают пустые строки."""
    print(" ", flush=True)


def banner():
    gap()
    for p, two, g in LOGO:
        print("  " + teal(p) + gray(two) + blue(g), flush=True)
    gap()
    print(f"  {gray('версия')} {version_text()}   {gray('время')} {now():%d.%m.%Y %H:%M} {gray(TZ_NAME)}", flush=True)
    gap()

    mail = check_mail()
    rows = [("Почта", f"{USER}  {gray('@ ' + HOST)}")]
    rows += [("", line) for line in mail]
    rows += [
        ("Отправитель", ", ".join(ALLOWED)),
        ("Опрос", poll_text()),
        ("", gray(f"письма с выгрузками: храню последние {KEEP} каждого типа" if KEEP else
                  "письма с выгрузками: храню все")),
    ]
    g_lines = check_garmin()
    rows.append(("", ""))
    rows.append(("Garmin", g_lines[0]))
    rows += [("", line) for line in g_lines[1:]]

    ok, info = notify.status()
    rows.append(("", ""))
    if notify.configured():
        rows.append(("Telegram", f"{OK if ok else FAIL} {green(info) if ok else red(info)}"))
        rows.append(("", gray("уведомления: " + (", ".join(notify.enabled_titles()) or "все выключены"))))
    else:
        rows.append(("Telegram", gray("не настроен — уведомления выключены")))

    width = max(len(k) for k, _ in rows) + 2
    for k, v in rows:
        print(f"  {bold(k.ljust(width)) if k else ' ' * width}{v}", flush=True)
    gap()
    print(gray("  " + "─" * 58), flush=True)
    gap()


# ---------- Garmin ----------
garmin_ok = None          # None — ещё не проверяли
garmin_checked = None
telegram_checked = None


def startup_message(prev):
    """Сводка для Telegram: версия, почта, Garmin, Telegram — как в баннере."""
    updated = bool(prev) and prev != VERSION
    title = (f"🔄 <b>PICOOC → Garmin обновлён</b>: {notify.esc(prev)} → {notify.esc(VERSION)}" if updated
             else "✅ <b>PICOOC → Garmin запущен</b>")
    lines = [title, f"Версия: <code>{notify.esc(version_text())}</code>"]
    if updated and COMMIT_MSG:
        lines.append(f"Изменение: <i>{notify.esc(COMMIT_MSG)}</i>")
    lines.append("")
    m_ok, m_text = STATUS.get("mail", (False, "не проверена"))
    lines.append(f"{'✅' if m_ok else '❌'} Почта: {notify.esc(m_text)}, проверка {poll_text()}")
    g_ok, g_text = STATUS.get("garmin", (False, "не проверен"))
    lines.append(f"{'✅' if g_ok else '❌'} Garmin: " + (f"вход выполнен — {notify.esc(g_text)}" if g_ok
                                                      else notify.esc(g_text)))
    lines.append(f"✅ Telegram: работает, {notify.route()}")
    lines.append(f"Уведомления: {notify.esc(', '.join(notify.enabled_titles()) or 'все выключены')}")
    return ("update" if updated else "startup"), "\n".join(lines)


def notify_garmin_auth(error):
    notify.send("garmin_auth",
                "⚠️ <b>Garmin: нужен повторный вход</b>\n"
                "Сессия Garmin недоступна — новые измерения не загружаются.\n\n"
                "Выполните на сервере:\n"
                f"<code>{notify.esc(LOGIN_CMD)}</code>\n\n"
                f"<i>{notify.esc(error)}</i>")


garmin_error = None


def garmin(quiet=False):
    """Вход в Garmin. При первой неудаче — уведомление, при восстановлении — строка в лог."""
    global garmin_ok, garmin_checked, garmin_error
    garmin_checked = now()
    try:
        api = connect(interactive=False)
    except Exception as e:
        garmin_error = e
        if garmin_ok is not False and not quiet:  # в баннере ошибку покажет сам баннер
            log(f"{FAIL} {red('Garmin: вход не выполнен')}: {e}")
            log(f"  выполните: {LOGIN_CMD}")
            notify_garmin_auth(e)
        garmin_ok = False
        raise
    if garmin_ok is False:
        FAILED.clear()  # письма, упавшие из-за разлогина, обработаются на следующем опросе
        if not quiet:
            log(f"{OK} Garmin: вход снова работает")
    garmin_ok = True
    return api


# ---------- почта ----------
@contextlib.contextmanager
def mailbox(readonly=False):
    """Открытый INBOX. Сертификат сервера проверяется: сам imaplib без явного контекста
    не проверяет ни сертификат, ни имя узла — пароль от почты мог бы перехватить посредник."""
    with imaplib.IMAP4_SSL(HOST, ssl_context=ssl.create_default_context(), timeout=IMAP_TIMEOUT) as imap:
        imap.login(USER, PASSWORD)
        imap.select("INBOX", readonly=readonly)
        yield imap


def criteria(*extra):
    """Условия поиска: письма от PICOOC_FROM отбирает сам почтовый сервер."""
    senders = [["FROM", f'"{a}"'] for a in ALLOWED]
    crit = senders.pop() if senders else []
    while senders:                       # IMAP: OR принимает ровно два условия
        crit = ["OR", *senders.pop(), *crit]
    return [*extra, *crit] or ["ALL"]


def allowed(sender):
    """Адрес из PICOOC_FROM — точное совпадение; запись без «@» — домен и его поддомены."""
    addr = parseaddr(sender)[1].lower()
    return any(addr == a if "@" in a else addr.endswith(("@" + a, "." + a)) for a in ALLOWED)


def text(h):
    return str(make_header(decode_header(h or "")))


def fetch(imap, uid):
    _, data = imap.uid("FETCH", uid, "(BODY.PEEK[])")
    return email.message_from_bytes(data[0][1])


def attachments(msg, folder):
    """Сохраняет вложения-таблицы (xlsx, в т.ч. с расширением .csv) и возвращает пути.
    Имена файлов зависят от языка приложения, тип определяется потом по содержимому."""
    paths = []
    for i, part in enumerate(msg.walk()):
        if part.get_content_maintype() == "multipart":
            continue
        data = part.get_payload(decode=True)
        if not data or not data.startswith(b"PK") or len(data) > MAX_ATTACHMENT_BYTES:  # xlsx = zip-архив
            continue
        p = pathlib.Path(folder) / f"{i}.xlsx"
        p.write_bytes(data)
        paths.append(p)
    return paths


def exports_of(msg):
    with tempfile.TemporaryDirectory() as tmp:
        return load_exports(attachments(msg, tmp))[0]


def records(n):
    form = ("запись" if n % 10 == 1 and n % 100 != 11 else
            "записи" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "записей")
    return f"{n} {form}"


def notify_uploaded(kind, rows):
    icon = {"weight": "⚖️", "bp": "🩺"}[kind]
    title = {"weight": "Новые взвешивания в Garmin", "bp": "Новые замеры давления в Garmin"}[kind]
    lines = [f"{icon} <b>{title}</b>"]
    for when, what in rows[:15]:
        lines.append(f"{notify.esc(when)} — <b>{notify.esc(what)}</b>")
    if len(rows) > 15:
        lines.append(f"<i>…и ещё {len(rows) - 15}</i>")
    notify.send(kind, "\n".join(lines))


def process(imap, uid):
    failed = FAILED.get(uid)   # (когда, ошибка) прошлой попытки
    if failed and now() - failed[0] < RETRY_EVERY:
        return
    msg = fetch(imap, uid)
    sender = text(msg["From"])
    if not allowed(sender):
        return  # чужие письма не трогаем вообще
    subject = clean(text(msg["Subject"]))  # тема идёт в лог — без переводов строк и escape-последовательностей
    try:
        exports = exports_of(msg)
        if not exports:
            raise ValueError("в письме нет выгрузок PICOOC (вес или давление)")
        api = garmin()
        todo = plan(api, exports)
        uploaded = {}
        total = sum(len(df) for df in todo.values())
        if total:  # молчим, если в выгрузке не было ничего нового
            counts = ", ".join(f"{LABEL[k].lower()} — {records(len(df))}" for k, df in exports.items())
            log(f"{blue('⬆')} {bold('Загружаю в Garmin')}: {records(total)}  {gray('выгрузка: ' + counts)}")
        done = 0
        for kind, df in todo.items():
            for _, r in df.iterrows():
                upload(api, kind, r)
                done += 1
                when, what = local(r.utc), describe(kind, r)
                uploaded.setdefault(kind, []).append((when, what))
                # строка появляется сразу после загрузки записи — по логу видно, что процесс идёт
                branch = gray("└" if done == total else "├")
                log(f"  {branch} {OK} {gray(f'[{done}/{total}]')} {LABEL[kind].lower()} {when}  {what}")
    except Exception as e:
        error = f"{type(e).__name__}: {e}"
        FAILED[uid] = (now(), error)
        if failed and failed[1] == error:
            return  # повтор с той же ошибкой: о ней уже сообщили, лог и Telegram не засоряем
        log(f"{FAIL} {red('ошибка обработки письма')} от {parseaddr(sender)[1]} — {subject}")
        log("  " + gray("│"), error)
        log("  письмо оставлено непрочитанным" + (", обработаю после входа в Garmin" if garmin_ok is False
                                                   else ", повторю через час"))
        if garmin_ok is not False:  # о разлогине уже сообщили отдельным уведомлением
            notify.send("errors", "❗ <b>Не удалось обработать письмо PICOOC</b>\n"
                                  f"<code>{notify.esc(error)}</code>\n"
                                  "Письмо оставлено непрочитанным, повторю через час.")
        return

    if FAILED.pop(uid, None):
        log(f"{OK} письмо от {parseaddr(sender)[1]} обработано при повторе")

    imap.uid("STORE", uid, "+FLAGS", "\\Seen")
    for kind, rows in uploaded.items():
        notify_uploaded(kind, rows)
    if KEEP:
        delete_older(imap)


def delete_older(imap):
    """Оставляет последние KEEP обработанных писем каждого типа, более старые удаляет.
    Письмо с весом и давлением удаляется, только когда лишнее по обоим типам."""
    _, data = imap.uid("SEARCH", None, *criteria("SEEN"))
    kept = {"weight": 0, "bp": 0}
    removed = 0
    for uid in sorted(data[0].split(), key=int, reverse=True):  # от новых к старым
        msg = fetch(imap, uid)
        if not allowed(text(msg["From"])):
            continue
        kinds = set(exports_of(msg))
        if not kinds:
            continue
        if all(kept[k] >= KEEP for k in kinds):
            imap.uid("STORE", uid, "+FLAGS", "\\Deleted")
            removed += 1
        else:
            for k in kinds:
                kept[k] += 1
    if removed:
        imap.expunge()
        log(gray(f"🗑 удалено старых писем с выгрузками: {removed}"))


def poll():
    with mailbox() as imap:
        _, data = imap.uid("SEARCH", None, *criteria("UNSEEN"))
        for uid in data[0].split():
            process(imap, uid)


def telegram_sent(kind, result, to=None):
    var = notify.VARS.get(kind, kind)
    what = f"уведомление «{notify.TITLES.get(kind, kind)}»"
    if result == "sent":
        log(f"{OK} Telegram: {what} доставлено {to or ''} {gray(f'({var}=on)')}")
    elif result == "queued":
        log(f"{WARN} Telegram: {what} не доставлено ({to}), отправлю, когда связь восстановится")
    elif result == "disabled":
        log(gray(f"· Telegram: {what} не отправлено — выключено ({var})"))
    # not_configured — Telegram не настроен вовсе, об этом и так сказано в баннере


def telegram_changed(ok, error):
    if ok:
        queued = notify.pending()
        log(f"{OK} Telegram снова работает" + (f", отправляю отложенные уведомления: {queued}" if queued else ""))
    else:
        log(f"{FAIL} Telegram: уведомления не доставляются: {error}")
        log("  уведомления будут отложены и отправлены, когда связь восстановится")


def main() -> None:
    global telegram_checked
    notify.on_change = telegram_changed
    notify.on_send = telegram_sent
    # В контейнере бот — PID 1, а PID 1 по умолчанию игнорирует SIGTERM: без этого
    # docker stop ждёт 10 с и убивает процесс (exit 137).
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    prev = previous_version()
    banner()
    if garmin_ok is False:
        notify_garmin_auth(garmin_error)
    if notify.configured():
        kind, message = startup_message(prev)
        if notify.available:
            notify.send(kind, message)
        elif notify.ENABLED[kind]:
            log(gray(f"· Telegram: уведомление «{notify.TITLES[kind]}» не отправлено — Telegram не отвечает "
                     "(см. баннер)"))
    mail_down = False
    while True:
        try:
            poll()
            if mail_down:
                log(f"{OK} почта снова доступна")
                mail_down = False
        except Exception as e:
            if not mail_down:  # пишем только при смене состояния, а не каждые POLL секунд
                log(f"{FAIL} {red('почта недоступна')}: {e!r}")
                notify.send("errors", "📭 <b>Почта недоступна</b>\n"
                                      f"<code>{notify.esc(e)}</code>\n"
                                      "Выгрузки PICOOC не читаются, пока почта не заработает.")
                mail_down = True
        # раз в сутки проверяем сессию Garmin, чтобы узнать о разлогине заранее,
        # а после разлогина — на каждом опросе, чтобы сразу подхватить новый вход
        if garmin_ok is False or garmin_checked is None or now() - garmin_checked >= GARMIN_CHECK_EVERY:
            try:
                garmin()
            except Exception:
                pass
        # Telegram — раз в час, а пока недоступен или есть очередь — на каждом опросе
        if notify.configured() and (notify.available is False or notify.pending() or
                                    telegram_checked is None or
                                    (now() - telegram_checked).total_seconds() >= notify.CHECK_EVERY_SECONDS):
            telegram_checked = now()
            notify.check()
        time.sleep(POLL)


if __name__ == "__main__":
    main()
