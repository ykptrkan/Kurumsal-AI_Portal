"""Yerel demoyu hazırlar ve sunar. --prepare yalnızca veriyi hazırlar."""
import argparse
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def local_secret(path):
    try:
        with path.open("x", encoding="utf-8") as output:
            value = secrets.token_urlsafe(42)
            output.write(value)
            return value
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true")
    parser.add_argument("--bind", default="127.0.0.1:2026")
    args = parser.parse_args()
    os.chdir(ROOT)
    data = Path(os.environ.get("PORTAL_DATA", ROOT / ".portal-data")).resolve()
    data.mkdir(parents=True, exist_ok=True)
    os.environ.update(PORTAL_DEMO="1", PORTAL_DATA=str(data), DJANGO_SETTINGS_MODULE="ai_portal.settings")
    os.environ.setdefault("DJANGO_SECRET_KEY", local_secret(data / "secret.key"))
    import django
    django.setup()
    from django.core.management import call_command
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from gems.models import Gem
    from rag.models import QAPair

    call_command("migrate", interactive=False)
    with transaction.atomic():
        user, created = get_user_model().objects.get_or_create(username="demo")
        if created:
            user.set_password(local_secret(data / "demo-password.txt"))
            user.save(update_fields=["password"])
        gem, _ = Gem.objects.get_or_create(name="Kurum Rehberi (Yerel Demo)", api_provider="local-demo",
                                         defaults={"system_prompt": "Örnek rehberden kaynak göster.", "model_name": "metin-arama"})
        QAPair.objects.get_or_create(gem=gem, question="Destek talebi nasıl açılır?", defaults={
            "answer": "Destek menüsünden yeni talep açın, konuyu seçin ve açıklamayı kaydedin.",
            "source_file_name": "Örnek çalışan rehberi"})
    print(f"Demo hesabı: demo | Parola dosyası: {data / 'demo-password.txt'}", flush=True)
    if not args.prepare:
        call_command("runserver", args.bind, use_reloader=False, insecure=True)


if __name__ == "__main__":
    main()
