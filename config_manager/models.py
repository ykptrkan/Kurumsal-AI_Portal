# config_manager/models.py
from django.db import models
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

class Theme(models.Model):
    name = models.CharField(max_length=100, verbose_name="Tema Adı (Türkçe)")
    code = models.CharField(max_length=50, unique=True, verbose_name="Tema Kodu (Örn: dark)")
    
    # Static klasöründeki dosyanın adı (örn: dark.css)
    css_filename = models.CharField(max_length=100, default="dark.css", verbose_name="CSS Dosya Adı")
    
    icon = models.CharField(max_length=50, default="fa-solid fa-palette", verbose_name="Menü İkonu")
    is_active = models.BooleanField(default=True, verbose_name="Aktif mi?")

    class Meta:
        verbose_name = "Arayüz Teması"
        verbose_name_plural = "Arayüz Temaları"
        ordering = ['name']

    def __str__(self):
        return self.name

class Font(models.Model):
    name = models.CharField(max_length=100, verbose_name="Yazı Tipi Adı (Örn: Inter Regular)")
    font_family = models.CharField(max_length=100, default="Inter", verbose_name="CSS Font Family (Örn: Inter)")
    
    # Static klasöründeki dosyanın adı (örn: Inter_18pt-Regular.ttf)
    font_filename = models.CharField(max_length=100, verbose_name="Font Dosya Adı (.ttf vb.)")
    
    is_active = models.BooleanField(default=True, verbose_name="Aktif mi?")

    class Meta:
        verbose_name = "Yazı Tipi (Font)"
        verbose_name_plural = "Yazı Tipleri (Fontlar)"
        ordering = ['name']

    def __str__(self):
        return self.name

class SiteConfig(models.Model):
    company_name = models.CharField(max_length=100, default="Kurumsal AI-Portal", verbose_name="Firma Adı")
    portal_title = models.CharField(max_length=100, default="Kurumsal AI Asistanı", verbose_name="Tarayıcı Sekme Başlığı")
    
    # Portal ismi için bölümlü yapı (Örn: AI + Portal)
    portal_name_p1 = models.CharField(max_length=25, default="AI ", verbose_name="Portal İsmi (1. Parça)")
    portal_name_p2 = models.CharField(max_length=25, default="Portal", verbose_name="Portal İsmi (2. Parça)")
    
    # Backoffice ismi için bölümlü yapı (Örn: Back + office)
    backoffice_name_p1 = models.CharField(max_length=25, default="Back", verbose_name="Backoffice İsmi (1. Parça)")
    backoffice_name_p2 = models.CharField(max_length=25, default="office", verbose_name="Backoffice İsmi (2. Parça)")

    # ImageField yerine FileField kullanıyoruz ve uzantıları kısıtlıyoruz
    logo_image = models.FileField(
        upload_to="site_assets/", 
        null=True, blank=True, 
        verbose_name="Firma Logosu",
        validators=[FileExtensionValidator(allowed_extensions=['svg', 'png', 'jpg', 'jpeg'])]
    )
    
    favicon_image = models.FileField(
        upload_to="site_assets/", 
        null=True, blank=True, 
        verbose_name="Sekme İkonu (Favicon)",
        validators=[FileExtensionValidator(allowed_extensions=['svg', 'png', 'ico', 'jpg', 'jpeg'])]
    )
    
    welcome_text = models.CharField(max_length=255, default="Yönetim Paneline Hoş Geldiniz", verbose_name="Karşılama Metni", null=True, blank=True)
    footer_text = models.CharField(max_length=255, default="© 2026 AI Portal - IT Departmanı", verbose_name="Footer Metni", null=True, blank=True)

    class Meta:
        verbose_name = "Genel Site Ayarı"
        verbose_name_plural = "Genel Site Ayarları"

    def save(self, *args, **kwargs):
        # Eğer bu yeni bir kayıt ise (pk yoksa) ve içeride zaten bir kayıt varsa hata fırlat
        if not self.pk and SiteConfig.objects.exists():
            raise ValidationError("Sistemde zaten bir site ayarı mevcut. Sadece mevcut ayarı güncelleyebilirsiniz.")
        
        # ID'yi her zaman 1 olmaya zorla
        self.pk = 1
        super(SiteConfig, self).save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        pass # Silinmesini engellemek için delete metodunu etkisiz kılıyoruz

    @classmethod
    def load(cls):
        # Ayarları çekmek için kolaylaştırıcı metot. Yoksa varsayılan değerlerle oluşturur.
        obj, created = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self):
        return f"Sistem Yapılandırması ({self.company_name})"