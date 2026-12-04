"""Yerel tam kurulum için yalnız ilk çalıştırmada .env oluşturur."""
from pathlib import Path
from secrets import token_urlsafe


def main():
    root = Path(__file__).resolve().parent
    values = {"DJANGO_SECRET_KEY": token_urlsafe(48), "DB_PASSWORD": token_urlsafe(32)}
    lines = (root / ".env.example").read_text(encoding="utf-8").splitlines()
    try:
        with (root / ".env").open("x", encoding="utf-8") as target:
            for line in lines:
                key = line.partition("=")[0]
                target.write((f"{key}={values[key]}" if key in values else line) + "\n")
    except FileExistsError:
        print("Mevcut .env korundu.")


if __name__ == "__main__":
    main()
