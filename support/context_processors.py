from backoffice.models import Notification

def support_notifications(request):
    """
    Giriş yapmış kullanıcılar (özellikle adminler) için okunmamış 
    bildirim sayısını ve son 5 bildirimi tüm şablonlara gönderir.
    """
    if request.user.is_authenticated:
        # Sadece bu kullanıcıya ait bildirimleri çek
        notifications = Notification.objects.filter(user=request.user).order_by('-created_at')
        
        # Okunmamış bildirim sayısı (Badge/Sayaç için)
        unread_count = notifications.filter(is_read=False).count()
        
        # Menüde listelenecek son 5 bildirim
        latest_notifs = notifications[:5]
        
        return {
            'unread_notif_count': unread_count,
            'latest_notifications': latest_notifs
        }
    
    # Kullanıcı giriş yapmamışsa boş değerler döndür
    return {
        'unread_notif_count': 0,
        'latest_notifications': []
    }