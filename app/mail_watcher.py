"""Следит за почтовым ящиком и прогоняет выгрузки Picooc через picooc_to_garmin.py.

Переменные окружения:
  IMAP_USER, IMAP_PASSWORD  — ящик и пароль для внешнего приложения
  PICOOC_FROM               — отправитель(и) Picooc через запятую, по умолчанию service_int@picooc.com
  IMAP_HOST                 — по умолчанию imap.mail.ru
  POLL_SECONDS              — период опроса, по умолчанию 300
  TZ                        — часовой пояс логов, по умолчанию Europe/Moscow
  GARMIN_TOKENS             — папка с токенами Garmin (по умолчанию /tokens)
  NO_COLOR                  — если задана, логи без цвета

Берутся только непрочитанные письма от PICOOC_FROM. Успешно обработанное письмо
помечается прочитанным. Если синхронизация не удалась, письмо остаётся непрочитанным
(это видно в почтовом клиенте) и повторно пробуется только после перезапуска
контейнера — чтобы не долбить Garmin каждые 5 минут. Подробности — в логах.
"""
import datetime as dt
import email, imaplib, os, pathlib, signal, subprocess, sys, tempfile, time
from email.header import decode_header, make_header
from email.utils import parseaddr
from zoneinfo import ZoneInfo

HOST = os.environ.get("IMAP_HOST", "imap.mail.ru")
USER = os.environ["IMAP_USER"]
PASSWORD = os.environ["IMAP_PASSWORD"]
DEFAULT_FROM = "service_int@picooc.com"   # с этого адреса Picooc присылает выгрузки
ALLOWED = [a.strip().lower() for a in (os.environ.get("PICOOC_FROM") or DEFAULT_FROM).split(",") if a.strip()]
POLL = int(os.environ.get("POLL_SECONDS", "300"))
TZ_NAME = os.environ.get("TZ") or "Europe/Moscow"
TZ = ZoneInfo(TZ_NAME)
TOKENS = os.environ.get("GARMIN_TOKENS", "/tokens")
VERSION = (os.environ.get("APP_VERSION") or "dev")[:7]
SYNC = pathlib.Path(__file__).with_name("picooc_to_garmin.py")
FAILED = set()   # Message-ID писем с ошибкой — до перезапуска не повторяем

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
OK, FAIL, WARN = green("✓"), red("✗"), yell("!")

LOGO = [  # «Picooc 2 Garmin», шрифт figlet small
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


# ---------- проверки при старте ----------
def check_mail():
    try:
        with imaplib.IMAP4_SSL(HOST) as imap:
            imap.login(USER, PASSWORD)
            imap.select("INBOX", readonly=True)
            _, data = imap.search(None, *criteria())
            n = len(data[0].split())
        return [f"{OK} {green('вход выполнен')}, новых писем от Picooc: {bold(n)}"]
    except Exception as e:
        return [f"{FAIL} {red('вход не выполнен')}", red(f"{type(e).__name__}: {e}"),
                yell("проверьте IMAP_USER, IMAP_PASSWORD (пароль для внешнего приложения) и IMAP_HOST")]


def check_garmin():
    """Возвращает строки про аккаунт и последние данные в Garmin."""
    try:
        from garminconnect import Garmin
        api = Garmin()
        api.login(TOKENS)
    except Exception as e:
        return [f"{FAIL} {red('вход не выполнен')}",
                red(f"{type(e).__name__}: {e}"),
                yell("выполните в консоли контейнера: python login.py, затем перезапустите контейнер")]

    name = api.get_full_name() or "?"
    display = getattr(api, "display_name", None)
    lines = [f"{OK} {green('вход выполнен')}: {bold(name)}" + (gray(f"  ({display})") if display and display != name else "")]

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


def banner():
    print(flush=True)
    for p, two, g in LOGO:
        print("  " + teal(p) + gray(two) + blue(g), flush=True)
    print(flush=True)
    print(f"  {gray('версия')} {VERSION}   {gray('время')} {now():%d.%m.%Y %H:%M} {gray(TZ_NAME)}", flush=True)
    print(flush=True)

    mail = check_mail()
    rows = [("Почта", f"{USER}  {gray('@ ' + HOST)}")]
    rows += [("", line) for line in mail]
    rows += [
        ("Отправитель", ", ".join(ALLOWED)),
        ("Опрос", f"каждые {POLL // 60} мин" if POLL % 60 == 0 else f"каждые {POLL} с"),
    ]
    garmin = check_garmin()
    rows.append(("", ""))
    rows.append(("Garmin", garmin[0]))
    rows += [("", line) for line in garmin[1:]]

    width = max(len(k) for k, _ in rows) + 2
    for k, v in rows:
        print(f"  {bold(k.ljust(width)) if k else ' ' * width}{v}", flush=True)
    print(flush=True)
    print(gray("  " + "─" * 58), flush=True)
    print(flush=True)


# ---------- почта ----------
def criteria():
    crit = ["UNSEEN"]
    if len(ALLOWED) == 1:
        crit += ["FROM", f'"{ALLOWED[0]}"']   # фильтр на стороне почтового сервера
    return crit


def allowed(sender):
    addr = parseaddr(sender)[1].lower()
    return bool(ALLOWED) and any(addr == a or addr.endswith("@" + a) or addr.endswith("." + a)
                                 for a in ALLOWED)


def text(h):
    return str(make_header(decode_header(h or "")))


def xlsx_attachments(msg, folder):
    """Сохраняет вложения-таблицы (xlsx, в т.ч. с расширением .csv) и возвращает пути."""
    paths = []
    for i, part in enumerate(msg.walk()):
        if part.get_content_maintype() == "multipart":
            continue
        name = text(part.get_filename())
        data = part.get_payload(decode=True)
        if not name or not data or not data.startswith(b"PK"):  # xlsx = zip-архив
            continue
        safe = "".join(ch for ch in name if ch.isalnum() or ch in " ._-") or f"file{i}.xlsx"
        p = pathlib.Path(folder) / f"{i}_{safe}"
        p.write_bytes(data)
        paths.append(p)
    return paths


def process(imap, num):
    _, data = imap.fetch(num, "(BODY.PEEK[])")
    msg = email.message_from_bytes(data[0][1])
    sender, subject = text(msg["From"]), text(msg["Subject"])
    mid = msg["Message-ID"] or f"{sender}|{subject}|{msg['Date']}"
    if mid in FAILED or not allowed(sender):
        return  # чужие письма не трогаем вообще
    ok, out = False, []
    with tempfile.TemporaryDirectory() as tmp:
        files = xlsx_attachments(msg, tmp)
        if not files:
            out = ["в письме нет вложений-таблиц"]
        else:
            r = subprocess.run([sys.executable, "-u", str(SYNC), *map(str, files), "--yes", "--quiet"],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True)
            out = [l for l in (r.stdout + r.stderr).splitlines() if l.strip()]
            ok = r.returncode == 0
    if ok:
        imap.store(num, "+FLAGS", "\\Seen")
        uploaded = [l.strip() for l in out if l.strip().startswith("✓")]
        if uploaded:  # молчим, если в выгрузке не было ничего нового
            log(f"{bold('Загружено в Garmin')}  {gray('из письма от ' + parseaddr(sender)[1])}")
            for line in uploaded:
                log("  " + green("✓") + line[1:])
    else:
        FAILED.add(mid)
        log(f"{FAIL} {red('ошибка обработки письма')} от {parseaddr(sender)[1]} — {subject}")
        for line in out:
            log("  " + gray("│"), line)
        log("  письмо оставлено непрочитанным, повтор после перезапуска контейнера")


def poll():
    with imaplib.IMAP4_SSL(HOST) as imap:
        imap.login(USER, PASSWORD)
        imap.select("INBOX")
        _, data = imap.search(None, *criteria())
        for num in data[0].split():
            process(imap, num)


# В контейнере бот — PID 1, а PID 1 по умолчанию игнорирует SIGTERM: без этого
# docker stop ждёт 10 с и убивает процесс (exit 137).
signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

banner()
log(f"{OK} жду письма от Picooc")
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
            mail_down = True
    time.sleep(POLL)
