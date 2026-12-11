"""Уведомления в Telegram через Bot API (стандартная библиотека, без зависимостей).

Переменные окружения:
  TELEGRAM_BOT_TOKEN   — токен вашего бота от @BotFather
  TELEGRAM_API_URL     — адрес Bot API, по умолчанию https://api.telegram.org. Укажите свой
                         обратный прокси, если Telegram недоступен с сервера.
  TELEGRAM_CHAT        — куда писать: числовой chat_id или username (@name / name).
                         Username превращается в chat_id через getUpdates — для этого
                         нужно один раз написать боту /start. Найденный id кэшируется.
  NOTIFY_GARMIN_AUTH   — сессия Garmin истекла (по умолчанию: да)
  NOTIFY_ERRORS        — почта недоступна, письмо не обработано (по умолчанию: да)
  NOTIFY_WEIGHT        — загружены новые взвешивания (по умолчанию: нет)
  NOTIFY_BP            — загружены новые замеры давления (по умолчанию: нет)
"""
import html
import json
import os
import pathlib
import urllib.parse
import urllib.request

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
API_URL = (os.environ.get("TELEGRAM_API_URL") or "https://api.telegram.org").strip().rstrip("/")
PROXIED = API_URL != "https://api.telegram.org"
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
}
TITLES = {"garmin_auth": "вход в Garmin", "errors": "ошибки", "weight": "вес", "bp": "давление"}


def configured() -> bool:
    return bool(TOKEN and CHAT)


def _api(method: str, **params):
    data = urllib.parse.urlencode(params).encode() if params else None
    req = urllib.request.Request(f"{API_URL}/bot{TOKEN}/{method}", data=data)
    with urllib.request.urlopen(req, timeout=20) as r:
        body = json.load(r)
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


def status() -> tuple[bool, str]:
    """Проверка для стартового баннера: (ok, текст)."""
    if not configured():
        return False, "не настроен"
    try:
        bot = _api("getMe")
        chat = _chat_id()
        via = f" (через {urllib.parse.urlsplit(API_URL).netloc})" if PROXIED else ""
        return True, f"@{bot['username']} → {CHAT if not CHAT.lstrip('-').isdigit() else chat}{via}"
    except Exception as e:
        return False, str(e)


def send(kind: str, text_html: str) -> None:
    """Отправить уведомление, если этот вид включён. Ошибки Telegram не роняют бота."""
    if not (configured() and ENABLED.get(kind)):
        return
    try:
        _api("sendMessage", chat_id=_chat_id(), text=text_html, parse_mode="HTML",
             disable_web_page_preview="true")
    except Exception as e:
        print(f"Telegram: не удалось отправить уведомление: {e}", flush=True)


def esc(s) -> str:
    return html.escape(str(s))
