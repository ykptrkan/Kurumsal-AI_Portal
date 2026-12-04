# support/views.py
import json
from django.http import JsonResponse
from .models import Ticket

def create_ticket_ajax(request):
    """ Login sayfasından veya Portal içinden gelen AJAX taleplerini yakalar ve kaydeder """
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            subject = data.get('subject', 'Genel Destek').strip()
            message = data.get('message', '').strip()

            if not message:
                return JsonResponse({'status': 'error', 'message': 'Lütfen mesaj alanını doldurun.'}, status=400)

            # Ticket objesini başlat (Henüz kaydetme)
            ticket = Ticket(subject=subject, message=message)

            # Eğer kullanıcı sisteme giriş yapmışsa (Portal'dan atıyorsa)
            if request.user.is_authenticated:
                ticket.user = request.user
                # ÇÖZÜM BURADA: Admin listesinde "None" yazmaması için
                # Giriş yapan kullanıcının bilgilerini doğrudan alanlara kopyalıyoruz.
                ticket.sender_name = request.user.username
                ticket.sender_email = request.user.email
                
            # Eğer kullanıcı giriş yapmamışsa (Login ekranından atıyorsa)
            else:
                name = data.get('name', '').strip()
                email = data.get('email', '').strip()
                
                if not name or not email:
                    return JsonResponse({'status': 'error', 'message': 'Lütfen adınızı ve e-posta adresinizi girin.'}, status=400)
                
                ticket.sender_name = name
                ticket.sender_email = email

            # Veritabanına kaydet
            ticket.save()
            
            return JsonResponse({'status': 'success', 'message': 'Talebiniz başarıyla iletildi. IT birimi en kısa sürede sizinle iletişime geçecektir.'})
            
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': "Sistemde geçici bir hata oluştu, lütfen tekrar deneyin."}, status=500)
            
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek türü.'}, status=400)