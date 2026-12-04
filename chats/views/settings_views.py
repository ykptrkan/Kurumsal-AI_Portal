from django.views.decorators.http import require_POST
# chats/views/settings_views.py
import json
from django.shortcuts import redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponse
from django.urls import reverse

from chats.models import ChatSession
from chats.services.chat_utils import get_allowed_gems_for_user

@login_required(login_url='/login/')
@require_POST
def delete_chat(request, session_id):
    session = get_object_or_404(ChatSession, id=session_id, user=request.user)
    deleted_chat_url = reverse('chats:chat_room_with_id', kwargs={'username': request.user.username, 'session_number': session.session_number})
    session.delete()

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json'
    if is_ajax:
        return JsonResponse({'status': 'success', 'deleted_session_id': session_id, 'deleted_chat_url': deleted_chat_url})

    referer = request.META.get('HTTP_REFERER', '/')
    if deleted_chat_url in referer:
        return redirect('chats:chat_room') 
    return redirect(referer)

@login_required(login_url='/login/')
@require_POST
def update_gem(request, session_id, gem_id):
    session = get_object_or_404(ChatSession, id=session_id, user=request.user)
    allowed_gems = get_allowed_gems_for_user(request.user)
    new_gem = get_object_or_404(allowed_gems, id=gem_id)
    
    session.gem = new_gem
    session.save()
    if session.session_number is None: 
        session.save()

    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.content_type == 'application/json'
    if is_ajax:
        return JsonResponse({'status': 'success', 'message': 'Model başarıyla güncellendi.', 'new_gem_name': new_gem.name})

    return redirect('chats:chat_room_with_id', username=request.user.username, session_number=session.session_number)

@login_required(login_url='/login/')
def rename_chat(request, session_id):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            new_title = data.get('title', '').strip()
            session = get_object_or_404(ChatSession, id=session_id, user=request.user)
            if new_title:
                session.title = new_title[:100]
                session.save()
                return JsonResponse({'status': 'success', 'new_title': session.title})
        except Exception as e: 
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error'}, status=400)

@login_required(login_url='/login/')
def toggle_pin_chat(request, session_id):
    if request.method == 'POST':
        try:
            session = get_object_or_404(ChatSession, id=session_id, user=request.user)
            session.is_pinned = not session.is_pinned
            session.save()
            return JsonResponse({'status': 'success', 'is_pinned': session.is_pinned, 'message': 'Sohbet sabitlendi.' if session.is_pinned else 'Sabitleme kaldırıldı.'})
        except Exception as e: 
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@login_required(login_url='/login/')
def export_chat(request, session_id):
    session = get_object_or_404(ChatSession, id=session_id, user=request.user)
    messages = session.messages.all().order_by('created_at')

    content = f"# {session.title}\n"
    content += f"**Asistan:** {session.gem.name if session.gem else 'Kurumsal Asistan'}\n"
    content += f"**Oluşturulma Tarihi:** {session.created_at.strftime('%d.%m.%Y %H:%M')}\n"
    content += "---\n\n"

    for msg in messages:
        sender_name = "Siz" if msg.sender == "user" else (session.gem.name if session.gem else "Yapay Zeka")
        time_str = msg.created_at.strftime('%H:%M')
        content += f"### {sender_name} ({time_str})\n{msg.content}\n\n"

    response = HttpResponse(content, content_type='text/markdown; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="AI_Sohbet_{session.id}.md"'
    return response