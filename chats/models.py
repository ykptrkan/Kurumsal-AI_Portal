# chats/models.py
from django.db import models, transaction
from django.db.models import F
from django.contrib.auth import get_user_model
from django.conf import settings
from gems.models import Gem

class ChatSession(models.Model):
    # Bir sohbetin kime ve hangi asistana ait olduğu
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='chat_sessions', verbose_name="Kullanıcı")
    gem = models.ForeignKey(Gem, on_delete=models.SET_NULL, null=True, related_name='chat_sessions', verbose_name="Kullanılan Asistan")
    
    # Kullanıcının kaçıncı sohbeti olduğunu tutan alan
    session_number = models.PositiveIntegerField(blank=True, null=True, verbose_name="Sohbet Sırası")
    
    # Sohbetin başlığı
    title = models.CharField(max_length=255, default="Yeni Sohbet", verbose_name="Sohbet Başlığı")
    
    # YENİ: Sohbet Sabitleme (Pin) Özelliği
    is_pinned = models.BooleanField(default=False, verbose_name="Sabitlenmiş Sohbet")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Son İşlem")

    class Meta:
        verbose_name = "Sohbet Oturumu"
        verbose_name_plural = "Sohbet Oturumları"
        # YENİ: Önce sabitlenenler (True olanlar) en üste, sonra en son güncellenenler
        ordering = ['-is_pinned', '-updated_at'] 

        constraints = [models.UniqueConstraint(fields=['user', 'session_number'], name='unique_user_chat_number')]

    def save(self, *args, **kwargs):
        if self.session_number is not None or not self._state.adding:
            return super().save(*args, **kwargs)
        with transaction.atomic():
            owner = get_user_model().objects.filter(pk=self.user_id)
            owner.update(last_chat_number=F('last_chat_number') + 1)
            self.session_number = owner.values_list('last_chat_number', flat=True).get()
            return super().save(*args, **kwargs)

    def __str__(self):
        gem_name = self.gem.name if self.gem else 'Bilinmeyen Asistan'
        pin_status = "📌 " if self.is_pinned else ""
        return f"{pin_status}[{self.session_number}] {self.user.username} - {gem_name} ({self.created_at.strftime('%Y-%m-%d %H:%M')})"


class Message(models.Model):
    # Mesajı kim gönderdi?
    SENDER_CHOICES = (
        ('user', 'Kullanıcı'),
        ('ai', 'Asistan'),
        ('system', 'Sistem Mesajı/Hata'),
    )

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages', verbose_name="Oturum")
    sender = models.CharField(max_length=10, choices=SENDER_CHOICES, verbose_name="Gönderen")
    
    # Mesajın asıl içeriği
    content = models.TextField(verbose_name="Mesaj İçeriği")
    
    # AI'ın bu mesaja cevap verirken harcadığı token miktarı (Maliyet hesabı için)
    tokens_used = models.IntegerField(default=0, blank=True, null=True, verbose_name="Harcanan Token")
    
    # YENİ: Yıldızlı Mesaj (Star) Özelliği
    is_starred = models.BooleanField(default=False, verbose_name="Yıldızlı Mesaj")
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Gönderilme Zamanı")

    class Meta:
        verbose_name = "Mesaj"
        verbose_name_plural = "Mesajlar"
        ordering = ['created_at'] # Mesajlar eskiden yeniye doğru sıralansın

    def __str__(self):
        star_status = "⭐ " if self.is_starred else ""
        return f"{star_status}{self.get_sender_display()} - {self.content[:30]}..."


class ChatFile(models.Model):
    """ Dosya yükleme ve AI'a yorumlatma için gerekli tablo """
    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='files', verbose_name="Oturum")
    file = models.FileField(upload_to='chat_files/%Y/%m/%d/', verbose_name="Yüklenen Dosya")
    
    # Otomatik doldurulacak alanlar
    file_type = models.CharField(max_length=20, blank=True, verbose_name="Dosya Tipi (Uzantı)") 
    file_name = models.CharField(max_length=255, blank=True, verbose_name="Orijinal Ad")
    
    # AI'nın okuyabilmesi için dosyadan çıkartılan saf metin
    content_summary = models.TextField(blank=True, verbose_name="Çıkartılan Metin")
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="Yüklenme Zamanı")

    class Meta:
        verbose_name = "Sohbet Dosyası"
        verbose_name_plural = "Sohbet Dosyaları"
        ordering = ['-uploaded_at'] # En son yüklenen dosya en üstte görünsün

    def __str__(self):
        return f"{self.file_name} ({self.session.title})"


class PromptTemplate(models.Model):
    # DİKKAT: verbose_text yerine verbose_name kullanıldı
    title = models.CharField(max_length=100, verbose_name="Şablon Başlığı")
    content = models.TextField(verbose_name="Prompt İçeriği (Komut)")
    icon = models.CharField(max_length=50, default="fa-solid fa-bolt", verbose_name="İkon Sınıfı (Örn: fa-solid fa-language)")
    is_active = models.BooleanField(default=True, verbose_name="Aktif mi?")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Prompt Şablonu"
        verbose_name_plural = "Prompt Şablonları"
        ordering = ['-created_at']

    def __str__(self):
        return self.title