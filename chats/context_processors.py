# chats/context_processors.py
from django.db.models import Q
from .models import ChatSession
from gems.models import Gem

def sidebar_sessions(request):
    if request.user.is_authenticated:
        user = request.user
        
        # 1. Kullanıcının geçmiş sohbet oturumları
        # YENİ: Önce sabitlenmiş olanları (-is_pinned), sonra en son güncellenenleri (-updated_at) sırala
        sessions = ChatSession.objects.filter(user=user).order_by('-is_pinned', '-updated_at')
        
        # 2. KURUMSAL YETKİLENDİRME (RBAC) MANTIĞI
        # Temel Sorgu: Sadece aktifleri al, Yasaklıları (Blacklist) KESİNLİKLE DIŞLA
        base_gems = Gem.objects.filter(is_active=True).exclude(blocked_users=user)
        
        # İzin Kuralları (Özel İzinli VEYA Herkese Açık VEYA Departman İzni)
        q_permission = Q(allowed_users=user) | Q(departments__isnull=True)
        
        if hasattr(user, 'department') and user.department:
            q_permission |= Q(departments=user.department)
            
        # Sonucu filtrele ve mükerrerleri temizle
        allowed_gems = base_gems.filter(q_permission).distinct()

        return {
            'sidebar_sessions': sessions,
            # Frontend (HTML) kodların bozulmasın diye key adını 'all_gems' olarak bırakıyoruz
            'all_gems': allowed_gems 
        }
        
    return {'sidebar_sessions': [], 'all_gems': []}