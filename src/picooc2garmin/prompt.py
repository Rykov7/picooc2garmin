"""Ввод в терминале: пароль со звёздочками и очистка вставленного текста.

getpass ничего не показывает, и при вставке непонятно, вставилось ли что-то. А веб-консоли
(Portainer, xterm.js) при вставке присылают служебные последовательности ESC[200~ … ESC[201~,
которые без очистки попадают прямо в пароль или почту.
"""
import codecs
import getpass
import os
import re
import sys

_ESC_SEQ = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[@-Z\\-_]")


def clean(text: str) -> str:
    """Убирает escape-последовательности (в том числе маркеры вставки) и управляющие символы."""
    text = _ESC_SEQ.sub("", text)
    return "".join(ch for ch in text if ch >= " " or ch == "\t").strip()


def ask(prompt: str) -> str:
    """Обычный ввод (почта, код) с очисткой от артефактов вставки."""
    return clean(input(prompt))


def secret(prompt: str) -> str:
    """Ввод пароля: вместо каждого символа печатается «*»."""
    if not sys.stdin.isatty():
        return clean(getpass.getpass(prompt))
    sys.stdout.write(prompt)
    sys.stdout.flush()
    try:
        chars = _read_windows() if os.name == "nt" else _read_posix()
    finally:
        sys.stdout.write("\n")
        sys.stdout.flush()
    return "".join(chars)


def _echo(text: str) -> None:
    sys.stdout.write(text)
    sys.stdout.flush()


def _feed(chars: list[str], ch: str) -> bool:
    """Обрабатывает один символ. Возвращает True, когда ввод закончен."""
    if ch in "\r\n":
        return True
    if ch == "\x03":
        raise KeyboardInterrupt
    if ch in "\x7f\x08":
        if chars:
            chars.pop()
            _echo("\b \b")
    elif ch == "\x15":  # Ctrl+U — стереть всё
        _echo("\b \b" * len(chars))
        chars.clear()
    elif ch >= " ":
        chars.append(ch)
        _echo("*")
    return False


def _read_posix() -> list[str]:
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")
    chars: list[str] = []
    pending = ""
    try:
        tty.setcbreak(fd)  # без эха и без построчной буферизации, Ctrl+C работает
        while True:
            data = os.read(fd, 1024)
            if not data:
                return chars
            pending += decoder.decode(data)
            while pending:
                if pending[0] == "\x1b":
                    m = _ESC_SEQ.match(pending)
                    if m:
                        pending = pending[m.end():]
                        continue
                    if len(pending) < 8:  # последовательность пришла не целиком — дочитаем
                        break
                    pending = pending[1:]
                    continue
                ch, pending = pending[0], pending[1:]
                if _feed(chars, ch):
                    return chars
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def _read_windows() -> list[str]:
    import msvcrt

    chars: list[str] = []
    while True:
        ch = msvcrt.getwch()
        if ch in ("\x00", "\xe0"):  # стрелки и функциональные клавиши — пропускаем
            msvcrt.getwch()
            continue
        if _feed(chars, ch):
            return chars
