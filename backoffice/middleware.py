from django.http import Http404
from django.core.exceptions import PermissionDenied
import json
import traceback
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth import get_user_model
from django.urls import reverse  # YENİ EKLENDİ
from .models import UserActivityLog, ErrorLog, Notification

User = get_user_model()

class UserActivityLogMiddleware(MiddlewareMixin):
    def process_request(self, request):
        if not hasattr(request, 'user') or not request.user.is_authenticated:
            return

        path = request.path
        method = request.method
        
        # Sistemi yormamak için statik, medya, admin paneli ve websocket isteklerini yoksay
        if path.startswith('/static/') or path.startswith('/media/') or path.startswith('/ws/') or path.startswith('/admin/') or 'favicon' in path:
            return
            
        # Bildirimleri kontrol eden arka plan (AJAX/GET) isteklerini loglayıp sayfayı çöpe çevirme
        if 'notifications' in path and method == 'GET':
            return 

        ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '')).split(',')[0]
        action = ""

        # ==========================================
        # 1. AKILLI URL PARÇALAYICI VE ÇEVİRMEN
        # ==========================================
        if method == 'GET':
            if path == '/': action = "Portal ana sayfasına giriş yaptı."
            elif '/chat/' in path: action = "Bir sohbet oturumunu görüntüledi."
            elif '/accounts/profile/' in path: action = "Kişisel profil ayarlarını görüntüledi."
            elif '/library/' in path: action = "Kişisel dosya kütüphanesini açtı."
            elif '/support/' in path: action = "Destek merkezini ziyaret etti."
            elif '/backoffice/dashboard/' in path: action = "[Yönetim] Analitik Dashboard'u inceledi."
            elif '/backoffice/users/' in path: action = "[Yönetim] Kullanıcı listesini görüntüledi."
            elif '/backoffice/departments/' in path: action = "[Yönetim] Departmanları inceledi."
            elif '/backoffice/chats/' in path: action = "[Yönetim] Sistemdeki tüm sohbetleri denetledi."
            elif '/backoffice/training-data/' in path: action = "[Yönetim] Kurumsal Hafıza (RAG) merkezine girdi."
            elif '/backoffice/gems/' in path: action = "[Yönetim] Yapay zeka modellerini inceledi."
            elif '/backoffice/system-logs/' in path: action = "[Yönetim] Sistem (Audit) loglarına baktı."
            elif '/backoffice/user-logs/' in path: action = "[Yönetim] Kullanıcı hareket kayıtlarını izledi."
            else: action = f"Sayfada gezindi: {path}"

        elif method == 'POST':
            if '/chat/send' in path or '/chat/stream' in path: action = "Yapay zekaya yeni bir mesaj/komut gönderdi."
            elif '/chat/update-gem/' in path: action = "Oturumdaki yapay zeka (Gem) asistanını değiştirdi."
            elif '/chat/rename/' in path: action = "Bir sohbetin başlığını yeniden adlandırdı."
            elif '/chat/delete/' in path: action = "Geçmiş bir sohbet oturumunu sildi."
            elif '/chat/toggle-pin/' in path: action = "Bir sohbeti sabitledi veya sabitini kaldırdı."
            
            elif '/accounts/update_theme/' in path: action = "Arayüz temasını (Karanlık/Aydınlık/Renk) değiştirdi."
            elif '/accounts/update_font/' in path: action = "Arayüz yazı tipini (Font) değiştirdi."
            elif '/accounts/logout/' in path: action = "Sistemden güvenli çıkış yaptı."
            
            elif '/support/create' in path: action = "Sistem yöneticilerine yeni bir destek talebi gönderdi."
            
            elif '/backoffice/training-data/add/' in path: action = "[Yönetim] Asistana yeni bir manuel Soru-Cevap öğretti."
            elif '/backoffice/training-data/edit/' in path: action = "[Yönetim] Kayıtlı bir eğitim verisini güncelledi."
            elif '/backoffice/training-data/delete/' in path: action = "[Yönetim] Kayıtlı bir eğitim verisini sildi."
            elif '/backoffice/training-data/bulk-delete/' in path: action = "[Yönetim] Eğitim verilerinde toplu silme işlemi yaptı."
            
            elif '/backoffice/document/delete/' in path: action = "[Yönetim] Asistana ait bir RAG (Kaynak) belgesini sildi."
            elif '/backoffice/document/generate-qa/' in path: action = "[Yönetim] RAG belgesinden otomatik soru-cevap türetti."
            else: action = f"Form gönderdi / İşlem yaptı: {path}"

        # ==========================================
        # 2. VERİTABANINA YAZMA İŞLEMİ
        # ==========================================
        if action:
            try:
                UserActivityLog.objects.create(
                    user=request.user,
                    action=action,
                    path=path,
                    ip_address=ip
                )
            except Exception:
                pass # Ufak bir loglama hatası ana sistemi asla durdurmamalı


# ==========================================
# 3. SİSTEM HATALARINI YAKALAMA VE LOGLAMA (YENİ)
# ==========================================
class ErrorLoggingMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        """
        Sistemde herhangi bir View veya fonksiyonda Exception (Python hatası) oluştuğunda çalışır.
        Yani 500 hatalarını yakalar.
        """
        if isinstance(exception, (Http404, PermissionDenied)):
            return None
        path = request.path
        
        # Admin veya static dosyalarında olan hataları genelde yoksaymak isteyebiliriz
        if path.startswith('/static/') or path.startswith('/media/'):
            return None

        # Hatayı tetikleyen kullanıcı (Giriş yapmamışsa anonimdir)
        user = request.user if hasattr(request, 'user') and request.user.is_authenticated else None
        ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '')).split(',')[0]
        
        # Hata Sınıfının Adı (Örn: ValueError, TypeError, IntegrityError)
        error_code = exception.__class__.__name__
        
        # Hatanın Cümlesi (Örn: "division by zero", "matching query does not exist")
        error_message = str(exception)
        
        # Tüm hata dökümü (Geliştiricinin hatayı çözebilmesi için kodun nerede patladığını gösterir)
        traceback_data = traceback.format_exc()

        try:
            # 1. Hatayı Veritabanına Kaydet
            error_log = ErrorLog.objects.create(
                error_code=error_code,
                error_message=error_message,
                path=path,
                traceback_data=traceback_data,
                user=user,
                ip_address=ip
            )
            
            # 2. Adminlere Acil Durum Bildirimi Gönder
            admin_users = User.objects.filter(role='admin')
            
            notification_title = f"Sistem Hatası: {error_code} (500)"
            notification_message = f"'{path}' yolunda kritik bir hata oluştu: {error_message[:100]}... Log ID: #{error_log.id}"
            
            for admin in admin_users:
                Notification.objects.create(
                    user=admin,
                    title=notification_title,
                    message=notification_message,
                    icon="fa-server",
                    icon_color="text-orange-500",
                    is_read=False,
                    url=reverse('backoffice:system_errors') # YENİ EKLENDİ: Hata sayfasına yönlendirme
                )
                
            print(f"\n[SİSTEM ALARMI] {path} üzerinde {error_code} hatası yakalandı. Adminlere bildirildi.\n")
            
        except Exception as e:
            # Eğer hata loglama sisteminin kendisi çökerse, döngüye girmemek için sessizce print et
            print(f"[KRİTİK UYARI] ErrorLoggingMiddleware hata yakalarken çöktü: {e}")
            
        # None döndürmek, Django'nun hatayı normal şekilde (500 sayfası ile) işlemeye devam etmesini sağlar.
        return None
        
    def process_response(self, request, response):
        """
        Exception fırlatmayan ama doğrudan 403 (Yetkisiz) veya 404 (Bulunamadı) dönen
        durumları yakalamak için response'u kontrol ediyoruz.
        """
        # Sadece 403 ve 404 durumlarına odaklanıyoruz
        if response.status_code in [403, 404]:
            path = request.path
            
            # Sistem içi önemsiz sorguları filtrele
            if path.startswith('/static/') or path.startswith('/media/') or 'favicon' in path:
                return response
                
            user = request.user if hasattr(request, 'user') and request.user.is_authenticated else None
            ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', '')).split(',')[0]
            
            error_code = str(response.status_code)
            error_message = "Sayfa Bulunamadı (Broken Link)" if response.status_code == 404 else "Yetkisiz Erişim Denemesi (Permission Denied)"
            
            try:
                # Hata Loguna kaydet
                ErrorLog.objects.create(
                    error_code=error_code,
                    error_message=error_message,
                    path=path,
                    user=user,
                    ip_address=ip
                )
                
                # Eğer bir kullanıcı (Admin olmayan) sürekli 403 (Yetkisiz erişim) alıyorsa admine bildirim atabiliriz
                if response.status_code == 403 and user:
                    admins = User.objects.filter(role='admin')
                    for admin in admins:
                        Notification.objects.create(
                            user=admin,
                            title=f"Güvenlik Uyarısı ({error_code})",
                            message=f"{user.username} isimli kullanıcı yetkisi olmayan bir sayfaya girmeye çalıştı: {path}",
                            icon="fa-shield-halved",
                            icon_color="text-red-500",
                            is_read=False,
                            url=reverse('backoffice:system_errors') # YENİ EKLENDİ: Hata sayfasına yönlendirme
                        )
            except Exception:
                pass
                
        return response