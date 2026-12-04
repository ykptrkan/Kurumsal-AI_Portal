"""Konteynerde sentetik veriyle yerel sohbeti doğrular."""
import argparse
import os
from uuid import uuid4
from secrets import token_urlsafe

import django
import requests


def check_local():
    from ai_portal.celery import app
    from django.core.files.base import ContentFile
    from django.contrib.auth import get_user_model
    from chats.models import ChatSession
    from gems.models import Gem
    from rag.models import Document
    from rag.document_service import document_service
    from rag.rag_service import rag_service

    suffix = uuid4().hex[:12]
    password = token_urlsafe(24)
    user = get_user_model().objects.create_user("kontrol-" + suffix, password=password)
    gem = Gem.objects.create(name="Test-" + suffix, model_name=os.environ["PORTAL_MODEL"],
                             api_provider="ollama", system_prompt="Belgeden kısa cevap ver.")
    doc = None
    try:
        assert app.control.inspect(timeout=6).ping(), "Celery worker yanıt vermedi"
        job = app.send_task("celery.accumulate", args=["portal-worker-ok"], kwargs={"index": 0})
        try:
            assert job.get(timeout=30) == "portal-worker-ok", "Redis görev sonucu beklenenden farklı"
        finally:
            job.forget()
        doc = Document.objects.create(gem=gem, original_filename="rehber.txt", file_type="txt",
                                      file=ContentFile(b"Test dolabinin kodu ZUMRUT-8246.", name="rehber.txt"))
        success, detail = document_service.process_document(doc.pk)
        if not success:
            raise RuntimeError(detail)
        assert "ZUMRUT-8246" in rag_service.search(gem.pk, "Dolabın kodu")[0]
        session = ChatSession.objects.create(user=user, gem=gem)
        with requests.Session() as client:
            host = "http://127.0.0.1:2026"
            client.get(host + "/login/", timeout=10).raise_for_status()
            response = client.post(host + "/login/", data={"username": user.username, "password": password,
                                   "csrfmiddlewaretoken": client.cookies["csrftoken"]}, timeout=20)
            response.raise_for_status()
            assert "sessionid" in client.cookies
            response = client.post(host + f"/chat/send-ajax/{session.pk}/",
                                   headers={"X-CSRFToken": client.cookies["csrftoken"]},
                                   json={"message": "Test dolabının kodunu belgeden söyle."}, timeout=360)
            response.raise_for_status()
            assert "ZUMRUT-8246" in response.text, "Model belge kodunu yanıtlamadı"
            assert session.messages.filter(sender="ai", content__contains="ZUMRUT-8246").exists()
        print("OK: PostgreSQL, Celery/Redis, MiniLM, FAISS ve HTTP üzerinden kaynaklı model yanıtı.")
    finally:
        if doc:
            doc.file.delete(save=False)
        rag_service.clear_gem_index(gem.pk)
        gem.delete()
        user.delete()


def main():
    parser = argparse.ArgumentParser()
    parser.parse_args()
    django.setup()
    check_local()


if __name__ == "__main__":
    main()
