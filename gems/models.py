# gems/models.py
from django.db import models
from django.conf import settings
from accounts.models import Department

class Gem(models.Model):
    name = models.CharField(max_length=100, verbose_name="Asistan Adı")
    description = models.TextField(blank=True, null=True, verbose_name="Kullanıcıya Görünen Açıklama")
    
    # AI'ın nasıl davranacağını belirleyen sistem komutu
    system_prompt = models.TextField(
        verbose_name="Sistem Talimatı (System Prompt)", 
        help_text="Örn: 'Sen bir İK uzmanısın. Sadece izin ve maaş politikaları hakkında cevap ver.'"
    )
    
    # =======================================================
    # YENİ: HİYERARŞİK MİRAS VE YETKİLENDİRME MİMARİSİ
    # =======================================================
    is_global_agent = models.BooleanField(
        default=False,
        verbose_name="Global Genel Ajan Yap",
        help_text="Seçilirse, bu ajanın veritabanı (RAG) hiyerarşinin en üstünde yer alır ve şirketteki TÜM normal ajanlar tarafından taranır."
    )
    
    is_specific_agent = models.BooleanField(
        default=False,
        verbose_name="Spesifik Genel Ajan Yap",
        help_text="Seçilirse, bu ajan bağımsız bir mikro uzmanlık havuzu olur (Örn: ISO 27001, Bilgi Güvenliği vb.). Sadece yetki verilen normal ajanlar buna erişebilir."
    )

    specific_agents = models.ManyToManyField(
        'self',
        symmetrical=False,
        blank=True,
        related_name='linked_normal_agents',
        verbose_name="Bağlı Spesifik Genel Ajanlar",
        limit_choices_to={'is_specific_agent': True},
        help_text="Bu normal asistanın, hangi mikro uzmanlık/genel ajanların döküman mirasına erişebileceğini seçin."
    )
    
    # =======================================================
    # KURUMSAL YETKİLENDİRME (RBAC - Role Based Access Control)
    # =======================================================
    departments = models.ManyToManyField(
        Department, 
        related_name='gems', 
        blank=True, 
        verbose_name="Yetkili Departmanlar",
        help_text="Eğer boş bırakılırsa bu asistan tüm şirkete açık olur."
    )

    allowed_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, 
        blank=True, 
        related_name='explicitly_allowed_gems', 
        verbose_name='Özel İzinli Kullanıcılar',
        help_text='Departmanından bağımsız olarak bu asistana her zaman ERİŞEBİLECEK personeller.'
    )
    
    blocked_users = models.ManyToManyField(
        settings.AUTH_USER_MODEL, 
        blank=True, 
        related_name='explicitly_blocked_gems', 
        verbose_name='Yasaklanmış Kullanıcılar',
        help_text='Departmanı yetkili olsa bile bu asistanı KULLANAMAYACAK personeller.'
    )

    # =======================================================
    # TEKNİK AYARLAR VE DİNAMİK MALİYET 
    # =======================================================
    api_provider = models.CharField(
        max_length=50, 
        default="groq", 
        verbose_name="API Sağlayıcı",
        help_text="Örn: groq, openrouter, openai, gemini"
    )
    
    model_name = models.CharField(
        max_length=100, 
        default="llama-3.3-70b-versatile", 
        verbose_name="Kullanılacak LLM Modeli",
        help_text="Sağlayıcıya ait tam model ismi (Örn: meta-llama/llama-3-8b-instruct)"
    )

    input_price = models.DecimalField(
        max_digits=10, 
        decimal_places=4, 
        default=0.0000,
        verbose_name="Girdi Fiyatı ($ / 1M)",
        help_text="1 Milyon Girdi (Prompt) token başına düşen Dolar (USD) maliyeti."
    )
    
    output_price = models.DecimalField(
        max_digits=10, 
        decimal_places=4, 
        default=0.0000,
        verbose_name="Çıktı Fiyatı ($ / 1M)",
        help_text="1 Milyon Çıktı (Completion) token başına düşen Dolar (USD) maliyeti."
    )
    
    icon = models.CharField(
        max_length=50, 
        default="fa-solid fa-robot", 
        blank=True,
        help_text="FontAwesome ikon class'ı (Örn: fa-solid fa-code)", 
        verbose_name="İkon"
    )
    
    is_active = models.BooleanField(default=True, verbose_name="Aktif mi?")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        verbose_name="Oluşturan Admin"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Yapay Zeka Ajanı (Gem)"
        verbose_name_plural = "Yapay Zeka Ajanları (Gems)"
        ordering = ['name']

    def __str__(self):
        return self.name