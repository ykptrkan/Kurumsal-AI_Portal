# rag/models.py
from django.db import models
from gems.models import Gem
from accounts.models import CustomUser

class Document(models.Model):
    """Yapay zekanın hafızasına (RAG) eklenecek kurumsal belgeler."""
    gem = models.ForeignKey(Gem, on_delete=models.CASCADE, related_name='documents', verbose_name="Asistan")
    file = models.FileField(upload_to='rag_documents/', verbose_name="Dosya")
    original_filename = models.CharField(max_length=255, verbose_name="Orijinal Dosya Adı")
    file_type = models.CharField(max_length=10, blank=True, null=True)
    uploaded_by = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, verbose_name="Yükleyen")
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    # RAG İşlem Durumları ve İçerik
    extracted_text = models.TextField(blank=True, null=True, verbose_name="Çıkarılan Ham Metin") # YENİ EKLENEN KRİTİK ALAN
    is_processed = models.BooleanField(default=False, verbose_name="Vektörleştirildi mi?")
    chunk_count = models.IntegerField(default=0, verbose_name="Parça Sayısı")
    processing_error = models.TextField(blank=True, null=True, verbose_name="İşlem Hatası")

    class Meta:
        verbose_name = "RAG Belgesi"
        verbose_name_plural = "RAG Belgeleri"

    def __str__(self):
        return self.original_filename


class QAPair(models.Model):
    """Belgelerden otomatik üretilen veya manuel eklenen Soru-Cevap çiftleri."""
    gem = models.ForeignKey(Gem, on_delete=models.CASCADE, related_name='qa_pairs', verbose_name="Asistan")
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name='qa_pairs', null=True, blank=True, verbose_name="Kaynak Belge")
    
    question = models.TextField(verbose_name="Soru")
    answer = models.TextField(verbose_name="Cevap")
    
    # --- YENİ EKLENEN MULTIMODAL ALANLAR (null=True, blank=True ile eskiler korunur) ---
    image_path = models.ImageField(
        upload_to='rag_images/', 
        null=True, 
        blank=True, 
        verbose_name="Görsel Referansı"
    )
    page_number = models.IntegerField(
        null=True, 
        blank=True, 
        verbose_name="Sayfa No (PDF/PPTX)"
    )
    timestamp = models.CharField(
        max_length=20, 
        null=True, 
        blank=True, 
        verbose_name="Zaman Damgası (Video/Ses)"
    )
    source_file_name = models.CharField(
        max_length=255, 
        null=True, 
        blank=True, 
        verbose_name="Kaynak Dosya Adı"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Eğitim Verisi (Soru-Cevap)"
        verbose_name_plural = "Eğitim Verileri (Soru-Cevap)"
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.gem.name}] S: {self.question[:50]}..."