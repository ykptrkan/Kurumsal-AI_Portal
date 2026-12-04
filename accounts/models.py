# accounts/models.py
from django.db import models
from django.contrib.auth.models import AbstractUser, UserManager
from django.contrib.sessions.models import Session  # YENİ EKLENDİ: Oturum (Session) tablosu için

class Department(models.Model):
    name = models.CharField(max_length=100, verbose_name="Departman Adı")
    description = models.TextField(blank=True, null=True, verbose_name="Açıklama")

    class Meta:
        verbose_name = "Departman"
        verbose_name_plural = "Departmanlar"
        ordering = ['name'] # Listelemede alfabetik sıralar

    def __str__(self):
        return self.name

class PortalUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields['role'] = 'admin'
        return super().create_superuser(username, email, password, **extra_fields)


class CustomUser(AbstractUser):
    """
    Standart Django User modelini ezip kendi kurumsal alanlarımızı ekliyoruz.
    Yeni kurguda yetkilendirme (admin, developer, user) 'role' alanı üzerinden yapılacak.
    """
    
    # 1. YENİ SİSTEM: KULLANICI STATÜLERİ (RBAC - Role Based Access Control)
    objects = PortalUserManager()
    last_chat_number = models.PositiveIntegerField(default=0, editable=False)

    ROLE_CHOICES = (
        ('admin', 'Sistem Yöneticisi'),
        ('developer', 'Geliştirici (Onaya Tabi)'),
        ('user', 'Standart Kullanıcı'),
    )
    
    role = models.CharField(
        max_length=20, 
        choices=ROLE_CHOICES, 
        default='user', 
        verbose_name="Kullanıcı Statüsü",
        help_text="Kullanıcının sistemdeki yetki seviyesini belirler."
    )
    
    # 2. Departman Ataması
    department = models.ForeignKey(
        Department, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='users', 
        verbose_name="Departman"
    )
    
    # 3. Yeni Sistem: config_manager üzerinden gelen Dinamik Tema Tercihi
    theme = models.ForeignKey(
        'config_manager.Theme', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Tema Tercihi"
    )
    
    # 4. Yeni Sistem: config_manager üzerinden gelen Dinamik Yazı Tipi (Font) Tercihi
    font = models.ForeignKey(
        'config_manager.Font', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Yazı Tipi Tercihi"
    )

    class Meta:
        verbose_name = "Kullanıcı"
        verbose_name_plural = "Kullanıcılar"

    def __str__(self):
        dept_name = self.department.name if self.department else "Departmansız"
        # Admin panelinde veya listelerde kullanıcının adının yanında rolünü de görelim
        return f"{self.username} [{self.get_role_display()}] ({dept_name})"

# ==========================================
# YENİ: BAĞLI CİHAZLAR (OTURUM) YÖNETİMİ
# ==========================================
class UserDeviceSession(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='device_sessions')
    session = models.OneToOneField(Session, on_delete=models.CASCADE)
    
    # Cihaz ve Bağlantı Detayları
    ip_address = models.GenericIPAddressField(blank=True, null=True, verbose_name="IP Adresi")
    user_agent = models.CharField(max_length=500, blank=True, null=True, verbose_name="Tarayıcı/Cihaz Bilgisi")
    
    # Kullanıcıya okunabilir formatta göstermek için (Örn: "Windows / Chrome")
    device_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Cihaz Adı")
    os_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="İşletim Sistemi")
    
    # Zaman Takibi
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Giriş Zamanı")
    last_activity = models.DateTimeField(auto_now=True, verbose_name="Son Hareket")

    class Meta:
        verbose_name = "Aktif Cihaz Oturumu"
        verbose_name_plural = "Aktif Cihaz Oturumları"
        ordering = ['-last_activity']

    def __str__(self):
        return f"{self.user.username} - {self.device_name} ({self.ip_address})"