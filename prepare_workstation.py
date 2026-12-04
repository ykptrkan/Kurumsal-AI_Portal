"""Tek konteynerin modeli ve yönetici hesabı için tekrar çalıştırılabilir hazırlık."""
import os
from pathlib import Path

import django
from start_demo import local_secret


def main():
    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import transaction
    from gems.models import Gem
    with transaction.atomic():
        users = get_user_model().objects
        if not users.filter(username="portal-admin").exists():
            password = local_secret(Path("/data/config/admin-password.txt"))
            users.create_superuser("portal-admin", password=password)
        model = os.environ["PORTAL_MODEL"]
        Gem.objects.get_or_create(api_provider="ollama", model_name=model,
                                  defaults={"name": model, "system_prompt": "Soruları Türkçe yanıtla ve belge kaynaklarını kullan."})
    print("Portal hazır. Hesap portal-admin, ilk parola /data/config/admin-password.txt dosyasındadır.", flush=True)


if __name__ == "__main__":
    main()
