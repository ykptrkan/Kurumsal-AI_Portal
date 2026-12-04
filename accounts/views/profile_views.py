# accounts/views/profile_views.py
import json
from django.shortcuts import render, redirect
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from config_manager.models import Theme, Font

@login_required
def profile_view(request):
    """
    Kullanıcının bilgilerini görüntülediği ve şifresini güvenlice değiştirdiği alan.
    """
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Şifreniz başarıyla güncellendi!')
            return redirect('accounts:profile')
        else:
            messages.error(request, 'Lütfen formdaki hataları kontrol edin.')
    else:
        form = PasswordChangeForm(request.user)
    
    return render(request, 'accounts/profile.html', {'form': form})

@login_required
@require_POST
def update_theme(request):
    """ AJAX ile gelen dinamik tema tercihini veritabanına kaydeder """
    try:
        data = json.loads(request.body)
        theme_code = data.get('theme')
        theme_obj = Theme.objects.filter(code=theme_code).first()
        
        if theme_obj:
            request.user.theme = theme_obj
            request.user.save()
            return JsonResponse({'status': 'success', 'message': 'Tema güncellendi'})
            
        return JsonResponse({'status': 'error', 'message': 'Tema bulunamadı'}, status=404)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)

@login_required
@require_POST
def update_font(request):
    """ AJAX ile gelen dinamik yazı tipi (font) tercihini veritabanına kaydeder """
    try:
        data = json.loads(request.body)
        font_id = data.get('font_id')
        
        if font_id:
            font_obj = Font.objects.filter(id=font_id).first()
            if font_obj:
                request.user.font = font_obj
                request.user.save()
                return JsonResponse({'status': 'success', 'message': 'Font güncellendi'})
        else:
            request.user.font = None
            request.user.save()
            return JsonResponse({'status': 'success', 'message': 'Varsayılan fonta dönüldü'})
            
        return JsonResponse({'status': 'error', 'message': 'Font bulunamadı'}, status=404)
    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=400)