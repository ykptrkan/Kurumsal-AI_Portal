# accounts/middleware.py
from django.utils.timezone import now
from django.contrib.sessions.models import Session
from .models import UserDeviceSession

class UserDeviceSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Önce kullanıcının isteğinin işlenmesine izin veriyoruz
        response = self.get_response(request)

        # Eğer kullanıcı giriş yapmışsa ve oturumu (session) varsa bilgileri yakala
        if request.user.is_authenticated and request.session.session_key:
            
            # 1. IP Adresini Çek (Eğer sunucu arkasındaysa gerçek IP'yi bulur)
            x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
            if x_forwarded_for:
                ip_address = x_forwarded_for.split(',')[0].strip()
            else:
                ip_address = request.META.get('REMOTE_ADDR')

            # 2. Tarayıcı (User-Agent) Metnini Çek
            ua_string = request.META.get('HTTP_USER_AGENT', '')
            
            # 3. İsimleri Temizle (user_agents kütüphanesi ile)
            try:
                from user_agents import parse
                parsed_ua = parse(ua_string)
                
                device_name = parsed_ua.browser.family
                if parsed_ua.device.family != "Other":
                    device_name += f" ({parsed_ua.device.family})"
                    
                os_name = f"{parsed_ua.os.family} {parsed_ua.os.version_string}".strip()
            except ImportError:
                # Kütüphane yüklenmemişse yedek metin
                device_name = "Bilinmeyen Tarayıcı"
                os_name = "Bilinmeyen İşletim Sistemi"

            # 4. Veritabanına Kaydet veya Güncelle
            try:
                # Django'nun o anki Session objesini bul
                session_obj = Session.objects.get(session_key=request.session.session_key)
                
                # Bizim tabloya cihazı ekle (Eğer zaten varsa last_activity güncellenir)
                UserDeviceSession.objects.update_or_create(
                    session_id=session_obj.session_key,
                    defaults={
                        'user': request.user,
                        'ip_address': ip_address,
                        'user_agent': ua_string[:500],
                        'device_name': device_name,
                        'os_name': os_name,
                        'last_activity': now()
                    }
                )
            except Session.DoesNotExist:
                # Kullanıcının session_key'i var ama veritabanında süresi dolup silinmişse atla
                pass

        return response