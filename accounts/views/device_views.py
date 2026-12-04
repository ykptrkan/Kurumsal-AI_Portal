# accounts/views/device_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from accounts.models import UserDeviceSession

@login_required
def active_sessions_view(request):
    sessions = UserDeviceSession.objects.filter(user=request.user).order_by('-last_activity')
    current_session_key = request.session.session_key
    
    context = {
        'sessions': sessions,
        'current_session_key': current_session_key
    }
    return render(request, 'accounts/active_sessions.html', context)

@login_required
def terminate_device_session(request, session_id):
    if request.method == 'POST':
        device_session = get_object_or_404(UserDeviceSession, id=session_id, user=request.user)
        
        if device_session.session.session_key == request.session.session_key:
            messages.error(request, "Şu an kullandığınız cihazdan çıkış yapmak için menüdeki 'Çıkış Yap' butonunu kullanmalısınız.")
        else:
            device_name = device_session.device_name
            device_session.session.delete()
            messages.success(request, f"{device_name} cihazındaki oturumunuz başarıyla sonlandırıldı.")
            
    return redirect('accounts:active_sessions')