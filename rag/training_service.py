# rag/training_service.py
from .tasks import generate_qa_from_document_task

class TrainingService:
    def start_qa_generation(self, document_id):
        # Eski yoran Threading sistemini tamamen çöpe attık!
        # .delay() komutu, görevi anında Redis kuyruğuna (Celery'ye) gönderir.
        from .models import Document
        if not Document.objects.filter(pk=document_id).exists():
            return False, "Belge bulunamadı."
        try:
            generate_qa_from_document_task.delay(document_id)
        except Exception:
            return False, "Görev kuyruğuna ulaşılamadı. Redis ve Celery hizmetlerini kontrol edip tekrar deneyin."
        
        return True, "Belge kuyruğa eklendi! İşlem arka planda Celery İşçileri tarafından yapılıyor."

training_service = TrainingService()
