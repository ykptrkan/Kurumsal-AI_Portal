# backoffice/views/common_views.py
import json
from django.http import JsonResponse
from django.urls import reverse
from django.shortcuts import redirect
from django.contrib import messages

def send_ajax_response(request, msg_text, redirect_url_name, is_error=False, pending=False, reload=False):
    """ Evrensel AJAX ve normal form yanıtlayıcı """
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json'
    
    if is_ajax:
        status_code = 'error' if is_error else 'success'
        return JsonResponse({'status': status_code, 'message': msg_text, 'pending': pending,
                             'reload': reload, 'redirect_url': reverse(redirect_url_name)})
    
    if is_error:
        messages.error(request, msg_text)
    else:
        messages.success(request, msg_text)
        
    try:
        url = reverse(redirect_url_name)
    except:
        url = redirect_url_name if redirect_url_name.startswith('/') else '/'
    return redirect(url)

# is_admin, is_developer, is_backoffice_user ve has_perm_or_is_admin fonksiyonlarını da buraya taşıyabilirsin, 
# ancak genellikle bu tür 'decorator' yardımcıları ayrı bir 'utils.py' veya 'permissions.py' dosyasında tutulur. 
# Şimdilik burada tutalım.
def is_admin(user): return user.is_authenticated and getattr(user, 'role', 'user') == 'admin'
def is_developer(user): return user.is_authenticated and getattr(user, 'role', 'user') == 'developer'
def is_backoffice_user(user): return user.is_authenticated and getattr(user, 'role', 'user') in ['admin', 'developer']
def has_perm_or_is_admin(perm_name):
    def check(user):
        if not user.is_authenticated: return False
        if getattr(user, 'role', 'user') == 'admin': return True
        return user.has_perm(perm_name)
    return check