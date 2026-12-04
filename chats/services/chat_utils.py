# chats/services/chat_utils.py
import re
import unicodedata
from django.db.models import Q
from gems.models import Gem

def normalize_tr(text):
    if not text: return ""
    text = text.replace('I', 'ı').replace('İ', 'i').lower().replace('ı', 'i')
    return unicodedata.normalize('NFKD', text).encode('ASCII', 'ignore').decode('utf-8')

def get_search_keywords(text):
    text = re.sub(r'[^\w\s]', ' ', text)
    words = text.split()
    stop_words = ['kimdir', 'nedir', 'nelerdir', 'kim', 'ne', 'hakkinda', 'bilgi', 'ver', 'nasil', 'acikla', 'yapilir', 'gorevleri', 'rolu', 'var', 'mi', 'mu', 'icin', 'ile']
    keywords = []
    for w in words:
        w_norm = normalize_tr(w)
        if w_norm in stop_words or len(w_norm) <= 2: continue
        suffixes = ['deki', 'daki', 'nden', 'ndan', 'nin', 'nun', 'den', 'dan', 'ten', 'tan', 'lar', 'ler', 'de', 'da', 'te', 'ta', 'yi', 'yu', 'in', 'un', 'i', 'u', 'e', 'a']
        for suf in suffixes:
            if w_norm.endswith(suf) and len(w_norm) - len(suf) >= 3:
                w_norm = w_norm[:-len(suf)]
                break 
        keywords.append(w_norm)
    return list(set(keywords))

def get_allowed_gems_for_user(user):
    base_gems = Gem.objects.filter(is_active=True).exclude(blocked_users=user)
    q_permission = Q(allowed_users=user) | Q(departments__isnull=True)
    if hasattr(user, 'department') and user.department:
        q_permission |= Q(departments=user.department)
    return base_gems.filter(q_permission).distinct()