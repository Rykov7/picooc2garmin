"""Уведомления в Telegram через Bot API (стандартная библиотека, без зависимостей).

Переменные окружения:
  TELEGRAM_BOT_TOKEN   — токен вашего бота от @BotFather
  TELEGRAM_API_URL     — домен Bot API, по умолчанию api.telegram.org (https:// подставляется сам). Укажите свой
                         обратный прокси, если Telegram недоступен с сервера.
  TELEGRAM_CHAT        — куда писать: числовой chat_id или username (@name / name).
                         Username превращается в chat_id через getUpdates — для этого
                         нужно один раз написать боту /start. Найденный id кэшируется.
  NOTIFY_GARMIN_AUTH   — сессия Garmin истекла (по умолчанию: да)
  NOTIFY_ERRORS        — почта недоступна, письмо не обработано (по умолчанию: да)
  NOTIFY_WEIGHT        — загружены новые взвешивания (по умолчанию: нет)
  NOTIFY_BP            — загружены новые замеры давления (по умолчанию: нет)
  NOTIFY_STARTUP       — при запуске бота: связь с Telegram проверена (по умолчанию: нет)
"""
import html
import json
import os
import pathlib
import urllib.error
import urllib.parse
import urllib.request

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
DEFAULT_API = "api.telegram.org"
API_URL = (os.environ.get("TELEGRAM_API_URL") or DEFAULT_API).strip().rstrip("/")
if "://" not in API_URL:          # обычно указывают только домен — схема всегда https
    API_URL = "https://" + API_URL
PROXIED = urllib.parse.urlsplit(API_URL).netloc != DEFAULT_API
CHAT = os.environ.get("TELEGRAM_CHAT", "").strip()
CACHE = pathlib.Path(os.environ.get("GARMIN_TOKENS") or "~/.garminconnect").expanduser() / "telegram_chat.json"

_TRUE = {"1", "true", "yes", "on", "да"}
_FALSE = {"0", "false", "no", "off", "нет"}


def flag(name: str, default: bool) -> bool:
    v = os.environ.get(name, "").strip().lower()
    return True if v in _TRUE else False if v in _FALSE else default


ENABLED = {
    "garmin_auth": flag("NOTIFY_GARMIN_AUTH", True),
    "errors": flag("NOTIFY_ERRORS", True),
    "weight": flag("NOTIFY_WEIGHT", False),
    "bp": flag("NOTIFY_BP", False),
    "startup": flag("NOTIFY_STARTUP", False),
}
VARS = {"garmin_auth": "NOTIFY_GARMIN_AUTH", "errors": "NOTIFY_ERRORS", "weight": "NOTIFY_WEIGHT",
        "bp": "NOTIFY_BP", "startup": "NOTIFY_STARTUP"}
TITLES = {"garmin_auth": "вход в Garmin", "errors": "ошибки", "weight": "вес", "bp": "давление",
          "startup": "проверка при запуске"}


def configured() -> bool:
    return bool(TOKEN and CHAT)


def _api(method: str, **params):
    data = urllib.parse.urlencode(params).encode() if params else None
    req = urllib.request.Request(f"{API_URL}/bot{TOKEN}/{method}", data=data)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            body = json.load(r)
    except urllib.error.HTTPError as e:
        # Telegram объясняет причину в теле ответа: {"ok":false,"description":"Forbidden: ..."}
        try:
            reason = json.loads(e.read()).get("description")
        except Exception:
            reason = None
        raise RuntimeError(f"{e.code}: {reason}" if reason else f"HTTP {e.code} {e.reason} "
                           "(ответ не от Telegram — проверьте прокси)") from None
    except Exception as e:  # токен бывает в тексте ошибки (URL) — не светим его в логах
        raise RuntimeError(str(e).replace(TOKEN, "***") if TOKEN else str(e)) from None
    if not body.get("ok"):
        raise RuntimeError(body.get("description", "Telegram API error"))
    return body["result"]


def _chat_id() -> str:
    """Числовой chat_id из TELEGRAM_CHAT; username ищется в getUpdates и кэшируется."""
    if CHAT.lstrip("-").isdigit():
        return CHAT
    name = CHAT.lstrip("@").lower()
    try:
        cache = json.loads(CACHE.read_text())
    except Exception:
        cache = {}
    if name in cache:
        return str(cache[name])
    for upd in _api("getUpdates", limit=100):
        msg = upd.get("message") or upd.get("edited_message") or {}
        user = msg.get("from") or {}
        if (user.get("username") or "").lower() == name:
            cache[name] = msg["chat"]["id"]
            try:
                CACHE.write_text(json.dumps(cache))
            except OSError:
                pass
            return str(cache[name])
    raise RuntimeError(f"не нашёл @{name}: напишите вашему боту /start и подождите минуту")


# ---------- доступность ----------
# Состояние меняется только по факту: удачный/неудачный запрос к Bot API.
# Сообщения, которые не удалось отправить, ждут в очереди и уходят, когда Telegram
# снова доступен — уведомление о разлогине Garmin не потеряется.
CHECK_EVERY_SECONDS = 3600
available = None          # None — ещё не проверяли
_pending: list[str] = []
_MAX_PENDING = 20

# watcher подставляет сюда функции логирования
on_change = lambda ok, error: None          # доступность Telegram изменилась
on_send = lambda kind, result, to=None: None  # судьба уведомления: sent / queued / disabled / not_configured


def _set_available(ok: bool, error: Exception | None = None) -> None:
    global available
    if ok != available:
        if available is not None or not ok:
            on_change(ok, None if ok else str(error))
        available = ok
    if ok:
        _flush()


def _flush() -> None:
    while _pending:
        text = _pending[0]
        try:
            _api("sendMessage", chat_id=_chat_id(), text=text, parse_mode="HTML",
                 disable_web_page_preview="true")
        except Exception:
            return
        _pending.pop(0)


def status() -> tuple[bool, str]:
    """Проверка для стартового баннера: (ok, текст)."""
    global available
    if not configured():
        return False, "не настроен"
    try:
        bot = _api("getMe")
        chat = _chat_id()
    except Exception as e:
        available = False
        return False, str(e)
    available = True
    via = f" (через {urllib.parse.urlsplit(API_URL).netloc})" if PROXIED else ""
    return True, f"@{bot['username']} → {CHAT if not CHAT.lstrip('-').isdigit() else chat}{via}"


def check() -> None:
    """Периодическая проверка (раз в час): getMe и, если надо, отправка очереди."""
    if not configured():
        return
    try:
        _api("getMe")
        _chat_id()
    except Exception as e:
        _set_available(False, e)
    else:
        _set_available(True)


def send(kind: str, text_html: str) -> None:
    """Отправить уведомление, если этот вид включён. Ошибки Telegram не роняют бота:
    недоставленное сообщение ставится в очередь и уйдёт после восстановления связи."""
    if not configured():
        on_send(kind, "not_configured")
        return
    if not ENABLED.get(kind):
        on_send(kind, "disabled")
        return
    try:
        msg = _api("sendMessage", chat_id=_chat_id(), text=text_html, parse_mode="HTML",
                   disable_web_page_preview="true")
    except Exception as e:
        if len(_pending) < _MAX_PENDING:
            _pending.append(text_html)
        on_send(kind, "queued", str(e))
        _set_available(False, e)
    else:
        # Telegram вернул сообщение — значит, оно доставлено в чат этого пользователя
        chat = (msg or {}).get("chat") or {}
        to = ("@" + chat["username"]) if chat.get("username") else (chat.get("first_name") or chat.get("id"))
        on_send(kind, "sent", to)
        _set_available(True)


def route() -> str:
    """Как бот ходит в Telegram — для сообщения о проверке связи."""
    if PROXIED:
        return f"через прокси <code>{esc(urllib.parse.urlsplit(API_URL).netloc)}</code>"
    return "напрямую, без прокси"


def pending() -> int:
    return len(_pending)


def esc(s) -> str:
    return html.escape(str(s))
