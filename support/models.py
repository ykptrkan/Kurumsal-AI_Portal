# support/models.py
from django.db import models
from django.conf import settings

class Ticket(models.Model):
    STATUS_CHOICES = (
        ('new', '🔴 Yeni (Bekliyor)'),
        ('in_progress', '🟡 İnceleniyor'),
        ('resolved', '🟢 Çözüldü'),
    )
    
    # Giriş yapmış kullanıcılar için
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True, related_name='support_tickets', verbose_name="Kayıtlı Kullanıcı")
    
    # Giriş yapmamış (Anonim) kullanıcılar için
    sender_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Kullanıcı Adı / Ad Soyad")
    sender_email = models.EmailField(blank=True, null=True, verbose_name="E-Posta Adresi")
    
    # Destek Talebi İçeriği
    subject = models.CharField(max_length=200, default="Genel Destek", verbose_name="Konu")
    message = models.TextField(verbose_name="Mesajınız / Sorununuz")
    
    # Durum ve Yönetim
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='new', verbose_name="Durum")
    is_read = models.BooleanField(default=False, verbose_name="Okundu mu?")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Gönderilme Tarihi")

    class Meta:
        verbose_name = "Destek Talebi"
        verbose_name_plural = "Destek Talepleri"
        ordering = ['-created_at']

    # Admin panelinde ve bildirimlerde ismin düzgün görünmesi için yardımcı fonksiyonlar
    def get_sender_name(self):
        if self.user:
            return self.user.username
        return self.sender_name or "Anonim Kullanıcı"

    def get_sender_email(self):
        if self.user:
            return self.user.email
        return self.sender_email or "Belirtilmedi"

    def __str__(self):
        return f"[{self.get_status_display()}] {self.get_sender_name()} - {self.subject}"