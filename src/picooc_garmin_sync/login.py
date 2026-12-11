"""picooc-garmin-login — разовый вход в Garmin, токены сохраняются в $GARMIN_TOKENS."""
from .garmin import login_interactive, tokens_path


def main() -> None:
    api = login_interactive()
    print(f"Готово, токены сохранены в {tokens_path()}. Аккаунт: {api.get_full_name()}")


if __name__ == "__main__":
    main()
