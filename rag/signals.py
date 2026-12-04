"""Silme işlemleri yönetim, onay ve cascade yollarında aynı temizliği uygular."""
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.conf import settings
from pathlib import Path

from .models import Document
from gems.models import Gem


@receiver(post_delete, sender=Document)
def document_deleted(sender, instance, **kwargs):
    from .rag_service import rag_service
    transaction.on_commit(lambda gem_id=instance.gem_id: rag_service.prune_gem_index(gem_id))
    progress = Path(settings.BASE_DIR) / 'rag_progress' / f'qa_progress_doc_{instance.pk}.json'
    transaction.on_commit(lambda: progress.unlink(missing_ok=True))


@receiver(post_delete, sender=Gem)
def gem_deleted(sender, instance, **kwargs):
    from .rag_service import rag_service
    transaction.on_commit(lambda gem_id=instance.pk: rag_service.clear_gem_index(gem_id))


from chats.models import ChatFile
from bookcase.models import UserFile


@receiver(post_delete, sender=Document)
@receiver(post_delete, sender=ChatFile)
@receiver(post_delete, sender=UserFile)
def attachment_deleted(sender, instance, **kwargs):
    if not instance.file:
        return
    storage, name = instance.file.storage, instance.file.name

    def remove_unreferenced_file():
        # Eski sürümde kitaplık ve sohbet aynı fiziksel dosyayı paylaşabiliyordu.
        if not any(model.objects.filter(file=name).exists() for model in (Document, ChatFile, UserFile)):
            storage.delete(name)

    transaction.on_commit(remove_unreferenced_file)
