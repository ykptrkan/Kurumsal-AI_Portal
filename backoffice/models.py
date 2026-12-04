# backoffice/models.py
from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from accounts.models import CustomUser

class ShadowRequest(models.Model):
    ACTION_CHOICES = (
        ('CREATE', 'Ekleme'),
        ('UPDATE', 'Güncelleme'),
        ('DELETE', 'Silme'),
    )

    # İşlemi yapan Developer
    developer = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='shadow_requests')
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    
    # HANGİ TABLO? (Örn: Gem, Department, QAPair)
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    
    # HANGİ SATIR? (Yeni eklemede ID henüz olmadığı için boş olabilir)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    content_object = GenericForeignKey('content_type', 'object_id')

    # Değişiklik verilerini JSON olarak tutuyoruz
    data = models.JSONField(null=True, blank=True, help_text="Yeni veya güncellenecek veriler")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Onay Bekleyen İşlem"
        verbose_name_plural = "Onay Bekleyen İşlemler"

    def __str__(self):
        return f"{self.developer.username} -> {self.content_type.model} ({self.get_action_display()})"

    # ADMİN ONAYLADIĞINDA ÇALIŞACAK FONKSİYON
    def apply_and_delete(self):
        obj = None
        model_class = self.content_type.model_class() 
        
        if self.action == 'CREATE':
            # JSON'daki verilerle yeni kayıt oluşturur
            obj = model_class.objects.create(**self.data)
            
        elif self.action == 'UPDATE':
            # Var olan kaydı bulur ve sadece güncellenen alanları değiştirir
            obj = model_class.objects.get(id=self.object_id)
            for key, value in self.data.items():
                setattr(obj, key, value)
            obj.save()
            
        elif self.action == 'DELETE':
            # Var olan kaydı siler
            obj = model_class.objects.get(id=self.object_id)
            obj.delete()
            
        else:
            raise ValueError("Geçersiz onay işlemi.")

        # İşlem onaylanıp veritabanına uygulandıktan sonra gölge kaydı sil
        self.delete()
        return obj


# ==========================================
# ASENKRON TOPLU VERİ İÇE AKTARMA MODELİ
# ==========================================
class BulkImportTask(models.Model):
    STATUS_CHOICES = (
        ('PENDING_APPROVAL', 'Admin Onayı Bekliyor'),
        ('PROCESSING', 'Arka Planda İşleniyor'),
        ('COMPLETED', 'Başarıyla Tamamlandı'),
        ('FAILED', 'Hata Oluştu'),
    )

    uploaded_by = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='bulk_imports')
    target_model = models.CharField(max_length=50, help_text="Örn: gem, department, qapair")
    file = models.FileField(upload_to='bulk_imports/')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='PENDING_APPROVAL')
    
    # İşlem sonuçları ve loglar (Hata ayıklamak için)
    total_rows = models.IntegerField(default=0)
    success_count = models.IntegerField(default=0)
    error_count = models.IntegerField(default=0)
    log_messages = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        verbose_name = "Toplu İçe Aktarma"
        verbose_name_plural = "Toplu İçe Aktarmalar"

    def __str__(self):
        return f"{self.target_model} Import - {self.get_status_display()}"


# ==========================================
# BİLDİRİM MERKEZİ (YENİ)
# ==========================================
class Notification(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='notifications')
    title = models.CharField(max_length=255)
    message = models.TextField(blank=True, null=True)
    icon = models.CharField(max_length=50, default="fa-solid fa-bell")
    icon_color = models.CharField(max_length=50, default="text-accent")
    url = models.CharField(max_length=255, blank=True, null=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Bildirim"
        verbose_name_plural = "Bildirimler"

    def __str__(self):
        return f"{self.user.username} - {self.title}"


# ==========================================
# İŞLEM GEÇMİŞİ VE DENETİM (AUDIT LOG)
# ==========================================
class SystemLog(models.Model):
    ACTION_CHOICES = (
        ('APPROVE', 'Onaylandı'),
        ('REJECT', 'Reddedildi'),
        ('AUTO', 'Sistem Otomatiği'),
    )
    
    action_type = models.CharField(max_length=20, choices=ACTION_CHOICES)
    target_table = models.CharField(max_length=100, help_text="Örn: Tema, Font, Gem")
    
    # İşlemi talep eden (Örn: Developer)
    developer = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='log_developer')
    
    # İşlemi onaylayan/reddeden (Örn: Admin)
    admin_reviewer = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, related_name='log_admin')
    
    summary = models.CharField(max_length=500)
    
    # Ne değişti? Tüm JSON yükünü saklıyoruz ki geçmişte ne olmuş görebilelim
    payload_data = models.JSONField(blank=True, null=True) 
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Sistem Logu"
        verbose_name_plural = "Sistem Logları"

    def __str__(self):
        admin_name = self.admin_reviewer.username if self.admin_reviewer else "Sistem"
        return f"[{self.get_action_type_display()}] {self.target_table} - Tarafından: {admin_name}"


# ==========================================
# KULLANICI HAREKETLERİ (ACTIVITY LOG) (YENİ)
# ==========================================
class UserActivityLog(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='activity_logs', null=True, blank=True)
    action = models.CharField(max_length=500, help_text="Örn: Sisteme giriş yaptı, Asistana soru sordu")
    path = models.CharField(max_length=500, help_text="Tıklanan veya ziyaret edilen URL")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Kullanıcı Hareket Logu"
        verbose_name_plural = "Kullanıcı Hareket Logları"

    def __str__(self):
        user_display = self.user.username if self.user else "Anonim"
        return f"{user_display} - {self.action} - {self.created_at.strftime('%d.%m.%Y %H:%M')}"
    


# ==========================================
# SİSTEM HATA LOGLARI (ERROR LOG)
# ==========================================
class ErrorLog(models.Model):
    error_code = models.CharField(max_length=50, help_text="Örn: 404, 403, 500, ValueError vb.")
    error_message = models.TextField(help_text="Hatanın kısa açıklaması")
    path = models.CharField(max_length=500, help_text="Hatanın yaşandığı URL")
    traceback_data = models.TextField(blank=True, null=True, help_text="500 kodlu kritik hatalar için detaylı döküm")
    
    # --- YENİ EKLENEN RETRY (YENİDEN DENE) ALANLARI ---
    task_name = models.CharField(max_length=255, blank=True, null=True, help_text="Başarısız olan Celery görevinin adı")
    task_args = models.JSONField(blank=True, null=True, help_text="Görevi tekrar başlatmak için gereken JSON parametreleri")
    # --------------------------------------------------

    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL, null=True, blank=True, related_name='encountered_errors')
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    
    is_resolved = models.BooleanField(default=False, help_text="Hata çözüldü mü?")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "Sistem Hatası (Error Log)"
        verbose_name_plural = "Sistem Hataları"

    def __str__(self):
        return f"[{self.error_code}] - {self.path} ({self.created_at.strftime('%d.%m.%Y %H:%M')})"