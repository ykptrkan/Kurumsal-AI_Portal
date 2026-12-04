# config_manager/context_processors.py
from django.conf import settings
from .models import Theme, Font, SiteConfig

def config_processor(request):
    return {
        'allow_speech': settings.PORTAL_ALLOW_SPEECH,
        'available_themes': Theme.objects.filter(is_active=True),
        'available_fonts': Font.objects.filter(is_active=True),
        'site_config': SiteConfig.load(), # Tüm HTML dosyalarından {{ site_config }} ile erişilebilir
    }