# chats/views/core_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.urls import reverse

from chats.models import ChatSession, PromptTemplate
from bookcase.models import UserFile
from chats.services.chat_utils import get_allowed_gems_for_user

@login_required(login_url='/login/')
def chat_room_view(request, username=None, session_number=None):
    all_user_sessions = ChatSession.objects.filter(user=request.user).order_by('-updated_at')
    active_prompts = PromptTemplate.objects.filter(is_active=True).order_by('-created_at')

    if username and session_number:
        if request.user.username != username:
            messages.error(request, "Bu sohbete erişim yetkiniz bulunmamaktadır.")
            return redirect('chats:chat_room')
        active_session = get_object_or_404(ChatSession, user=request.user, session_number=session_number)
    else:
        active_session = None

    chat_messages = active_session.messages.all().order_by('created_at') if active_session else []
    library_files = UserFile.objects.filter(user=request.user).order_by('-uploaded_at')

    context = {
        'active_session': active_session,
        'chat_messages': chat_messages, 
        'library_files': library_files,
        'sidebar_sessions': all_user_sessions,
        'active_prompts': active_prompts,
    }
    return render(request, 'chats/chat_room.html', context)

@login_required(login_url='/login/')
def create_new_chat(request):
    allowed_gems = get_allowed_gems_for_user(request.user)
    requested = request.GET.get('gem')
    if requested:
        selected_gem = get_object_or_404(allowed_gems, pk=requested) if requested.isdecimal() else None
    else:
        previous = ChatSession.objects.filter(user=request.user).order_by('-updated_at').values_list('gem_id', flat=True).first()
        selected_gem = allowed_gems.filter(pk=previous).first() or allowed_gems.first()
    if not selected_gem:
        if request.GET.get('ajax') == '1':
            return JsonResponse({'message': 'Hesabınıza erişilebilir bir asistan tanımlanmalı.'}, status=403)
        messages.warning(request, 'Hesabınıza erişilebilir bir asistan tanımlanmalı.')
        return redirect('chats:chat_room')
    new_session = ChatSession.objects.create(user=request.user, gem=selected_gem, title="Yeni Sohbet")
    
    url = reverse('chats:chat_room_with_id', kwargs={'username': request.user.username, 'session_number': new_session.session_number})
    
    if request.GET.get('ajax') == '1' or request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'status': 'success', 'url': url})
        
    return redirect(url)