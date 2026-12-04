# bookcase/models.py
import os
from django.db import models
from accounts.models import CustomUser

class UserFile(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='library_files', verbose_name="Kullanıcı")
    
    # YENİ EKLENEN ALAN: Dosyanın hangi sohbetten yüklendiğini tutar (Sohbetten yüklenmediyse BOŞ kalır)
    chat_session = models.ForeignKey('chats.ChatSession', on_delete=models.SET_NULL, null=True, blank=True, related_name='uploaded_files', verbose_name="İlgili Sohbet")
    
    file = models.FileField(upload_to='library/%Y/%m/', verbose_name="Dosya")
    file_name = models.CharField(max_length=255, blank=True, verbose_name="Dosya Adı")
    extension = models.CharField(max_length=20, blank=True, verbose_name="Uzantı")
    file_size = models.BigIntegerField(default=0, verbose_name="Boyut (Bayt)")
    uploaded_at = models.DateTimeField(auto_now_add=True, verbose_name="Yüklenme Tarihi")

    class Meta:
        verbose_name = "Kitaplık Dosyası"
        verbose_name_plural = "Kitaplık Dosyaları"
        ordering = ['-uploaded_at']

    def save(self, *args, **kwargs):
        if self.file:
            self.file_name = os.path.basename(self.file.name)
            ext = os.path.splitext(self.file.name)[1].lower().replace('.', '')
            self.extension = ext[:20]
            self.file_size = self.file.size
        super().save(*args, **kwargs)

    # YENİ ÖZELLİK: HTML şablonunda gruplama yaparken kullanılacak isim (Sohbet adı veya Kitaplık)
    @property
    def upload_source(self):
        if self.chat_session:
            return f"Sohbet: {self.chat_session.title}"
        return "Kitaplık (Doğrudan Yükleme)"

    def __str__(self):
        return f"{self.file_name} ({self.user.username})"