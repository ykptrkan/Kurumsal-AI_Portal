# chats/views/memory_views.py
import json
from django.shortcuts import render, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.contrib.contenttypes.models import ContentType
from django.urls import reverse
from django.utils import timezone
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model

from chats.models import Message
from rag.models import QAPair
from backoffice.models import ShadowRequest, Notification

User = get_user_model()

@login_required(login_url='/login/')
def starred_messages_view(request):
    starred_messages = Message.objects.filter(session__user=request.user, is_starred=True).order_by('-created_at')
    return render(request, 'chats/starred_messages.html', {'starred_messages': starred_messages})

@login_required(login_url='/login/')
def toggle_star_message(request, message_id):
    if request.method == 'POST':
        try:
            msg = get_object_or_404(Message, id=message_id, session__user=request.user)
            msg.is_starred = not msg.is_starred
            msg.save()
            return JsonResponse({'status': 'success', 'is_starred': msg.is_starred, 'message': 'Mesaj yıldızlandı.' if msg.is_starred else 'Yıldız kaldırıldı.'})
        except Exception as e: 
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@login_required(login_url='/login/')
def add_to_memory(request, message_id):
    if request.method == 'POST':
        try:
            ai_msg = get_object_or_404(Message, id=message_id, session__user=request.user, sender='ai')
            user_msg = Message.objects.filter(session=ai_msg.session, created_at__lt=ai_msg.created_at, sender='user').order_by('-created_at').first()

            if not user_msg:
                return JsonResponse({'status': 'error', 'message': 'Eşleşen kullanıcı sorusu bulunamadı.'})

            question = user_msg.content
            answer = ai_msg.content
            gem = ai_msg.session.gem

            if request.user.role == 'admin':
                QAPair.objects.create(gem=gem, question=question, answer=answer)
                return JsonResponse({'status': 'success', 'message': 'Soru-Cevap başarıyla kalıcı hafızaya eklendi.', 'pending': False})
            else:
                data = {
                    'gem_id': gem.id, 'question': question, 'answer': answer,
                    'summary_text': f"{request.user.username} tarafından yeni Soru-Cevap eklendi."
                }
                
                content_type = ContentType.objects.get_for_model(QAPair)
                shadow_req = ShadowRequest.objects.create(developer=request.user, action='CREATE', content_type=content_type, data=data)

                admins = User.objects.filter(role='admin')
                for admin in admins:
                    Notification.objects.create(
                        user=admin, title=f"<span class='text-yellow-500 font-bold'>{request.user.username}</span> hafıza onayı bekliyor.",
                        message=data['summary_text'], icon="fa-brain", icon_color="text-yellow-500", url=reverse('backoffice:review_requests')
                    )
                
                try:
                    channel_layer = get_channel_layer()
                    async_to_sync(channel_layer.group_send)(
                        "admin_notifications",
                        {
                            "type": "send_notification", "id": shadow_req.id,
                            "sender": f"__APPROVAL__{request.user.username}", 
                            "subject": "Hafızaya Ekleme (Soru-Cevap) İsteği", "time": timezone.now().strftime("%H:%M")
                        }
                    )
                except: pass
                
                return JsonResponse({'status': 'success', 'message': 'Hafızaya ekleme talebi Admin onayına gönderildi.', 'pending': True})

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)})
            
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'})