from django.views.decorators.http import require_POST
# backoffice/views/ai_views.py
import json
import os
import threading
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import user_passes_test, login_required
from django.http import JsonResponse
from django.core.files.storage import default_storage
from django.core.files import File
from django.urls import reverse
from django.utils import timezone
from django.contrib.contenttypes.models import ContentType
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.contrib import messages

from accounts.models import CustomUser, Department
from chats.models import PromptTemplate
from gems.models import Gem
from rag.models import Document, QAPair
from bookcase.models import UserFile
from backoffice.models import ShadowRequest, Notification

from rag.document_service import document_service
from rag.training_service import training_service
from .common_views import send_ajax_response, has_perm_or_is_admin, is_admin
from chats.models import ChatSession

# ==========================================
# YARDIMCI SERVİSLER (SHADOW & THREADS)
# ==========================================
def create_shadow_request_and_notify(developer, action, model_class, object_id, data, summary):
    if data is None: data = {}
    data['summary_text'] = summary

    shadow_req = ShadowRequest.objects.create(
        developer=developer, action=action,
        content_type=ContentType.objects.get_for_model(model_class),
        object_id=object_id, data=data
    )

    admins = CustomUser.objects.filter(role='admin')
    for admin in admins:
        Notification.objects.create(
            user=admin, title=f"{developer.username} onay bekliyor.",
            message=summary, icon="fa-stamp", icon_color="text-yellow-500",
            url=reverse('backoffice:review_requests')
        )

    try:
        channel_layer = get_channel_layer()
        async_to_sync(channel_layer.group_send)(
            "admin_notifications",
            {
                "type": "send_notification", "id": shadow_req.id,
                "sender": f"__APPROVAL__{developer.username}", 
                "subject": summary, "time": timezone.now().strftime("%H:%M")
            }
        )
    except Exception as e:
        print(f"WebSocket Bildirim Hatası: {str(e)}")
    return shadow_req

def process_direct_documents_in_background(doc_ids):
    for doc_id in doc_ids:
        try: document_service.process_document(doc_id)
        except Exception as e: print(f"RAG İşlem Hatası (Doc {doc_id}): {str(e)}")

def start_direct_doc_thread(doc_ids):
    if doc_ids:
        thread = threading.Thread(target=process_direct_documents_in_background, args=(doc_ids,))
        thread.daemon = True
        thread.start()


# ==========================================
# GEM (ASİSTAN) MODÜLÜ
# ==========================================
@user_passes_test(has_perm_or_is_admin('gems.view_gem'))
def gem_list(request):
    gems = Gem.objects.prefetch_related('documents', 'specific_agents').all().order_by('-id')
    departments = Department.objects.all()
    users = CustomUser.objects.filter(is_active=True).order_by('username')
    return render(request, 'backoffice/gems/gem_list.html', {'gems': gems, 'departments': departments, 'users': users})

@user_passes_test(has_perm_or_is_admin('gems.view_gem'))
def gem_add(request):
    if request.method == 'POST':
        # Checkbox girdilerini boolean değere eşitleme
        is_global = request.POST.get('is_global_agent') == 'on'
        is_specific = request.POST.get('is_specific_agent') == 'on'

        data = {
            'name': request.POST.get('name'), 
            'description': request.POST.get('description'),
            'system_prompt': request.POST.get('system_prompt'), 
            'api_provider': request.POST.get('api_provider'),
            'model_name': request.POST.get('model_name'), 
            'icon': request.POST.get('icon', 'fa-solid fa-robot'),
            'is_global_agent': is_global,
            'is_specific_agent': is_specific,
            'input_price': float(request.POST.get('input_price', 0.0) or 0.0),   
            'output_price': float(request.POST.get('output_price', 0.0) or 0.0), 
            '_specific_agents': request.POST.getlist('specific_agents'), # Miras Seçimleri
            '_departments': request.POST.getlist('departments'), 
            '_allowed_users': request.POST.getlist('allowed_users'),
            '_blocked_users': request.POST.getlist('blocked_users')
        }
        uploaded_files = request.FILES.getlist('documents')
        
        if request.user.role == 'admin':
            # Doğan TypeError hatası is_general_agent kaldırılarak ve yeni hiyerarşik alanlar verilerek çözüldü
            gem = Gem.objects.create(
                name=data['name'], description=data['description'], system_prompt=data['system_prompt'], 
                api_provider=data['api_provider'], model_name=data['model_name'], icon=data['icon'],
                is_global_agent=data['is_global_agent'], is_specific_agent=data['is_specific_agent'],
                input_price=data['input_price'], output_price=data['output_price']
            )
            # Many-to-Many ilişkilerin veritabanına nizamî olarak set edilmesi
            if not gem.is_global_agent and data['_specific_agents']:
                gem.specific_agents.set(data['_specific_agents'])
                
            gem.departments.set(data['_departments'])
            gem.allowed_users.set(data['_allowed_users'])
            gem.blocked_users.set(data['_blocked_users'])
            
            doc_ids = []
            for f in uploaded_files:
                ext = f.name.split('.')[-1].lower() if '.' in f.name else ''
                doc = Document.objects.create(gem=gem, file=f, original_filename=f.name, file_type=ext, uploaded_by=request.user)
                doc_ids.append(doc.id)
            
            start_direct_doc_thread(doc_ids)
            return send_ajax_response(request, f"'{data['name']}' asistanı oluşturuldu.", 'backoffice:gem_list')
        else:
            shadow_files = []
            if uploaded_files and request.user.has_perm('rag.add_document'):
                for f in uploaded_files:
                    path = default_storage.save(f'shadow_files/{f.name}', f)
                    shadow_files.append({'name': f.name, 'path': path})
            
            if shadow_files: data['_shadow_files'] = shadow_files
            summary = f"Yeni Asistan Ekleme Talebi: '{data['name']}'"
            if is_specific: summary += " (Mikro Uzmanlık)"
            elif is_global: summary += " (Global)"
            
            create_shadow_request_and_notify(request.user, 'CREATE', Gem, None, data, summary)
            return send_ajax_response(request, "Asistan ve belge oluşturma talebiniz onaya gönderildi.", 'backoffice:gem_list')
            
    return redirect('backoffice:gem_list')

@user_passes_test(has_perm_or_is_admin('gems.view_gem'))
def gem_edit(request, gem_id):
    gem = get_object_or_404(Gem, id=gem_id)
    if request.method == 'POST':
        is_global = request.POST.get('is_global_agent') == 'on'
        is_specific = request.POST.get('is_specific_agent') == 'on'

        data = {
            'name': request.POST.get('name'), 
            'description': request.POST.get('description'),
            'system_prompt': request.POST.get('system_prompt'), 
            'api_provider': request.POST.get('api_provider'),
            'model_name': request.POST.get('model_name'), 
            'icon': request.POST.get('icon', 'fa-solid fa-robot'),
            'is_global_agent': is_global,
            'is_specific_agent': is_specific,
            'input_price': float(request.POST.get('input_price', 0.0) or 0.0),   
            'output_price': float(request.POST.get('output_price', 0.0) or 0.0), 
            '_specific_agents': request.POST.getlist('specific_agents'), # Miras Seçimleri
            '_departments': request.POST.getlist('departments'), 
            '_allowed_users': request.POST.getlist('allowed_users'),
            '_blocked_users': request.POST.getlist('blocked_users')
        }
        uploaded_files = request.FILES.getlist('documents')
        
        if request.user.role == 'admin':
            for k, v in data.items():
                if not k.startswith('_'): setattr(gem, k, v)
            gem.save()
            
            # Düzenleme esnasında Many-to-Many miras ve yetki bağlarının eşitlenmesi
            if not gem.is_global_agent and data['_specific_agents']:
                gem.specific_agents.set(data['_specific_agents'])
            else:
                gem.specific_agents.clear()

            gem.departments.set(data['_departments'])
            gem.allowed_users.set(data['_allowed_users'])
            gem.blocked_users.set(data['_blocked_users'])
            
            doc_ids = []
            for f in uploaded_files:
                ext = f.name.split('.')[-1].lower() if '.' in f.name else ''
                doc = Document.objects.create(gem=gem, file=f, original_filename=f.name, file_type=ext, uploaded_by=request.user)
                doc_ids.append(doc.id)
                
            start_direct_doc_thread(doc_ids)
            return send_ajax_response(request, f"'{gem.name}' güncellendi.", 'backoffice:gem_list')
        else:
            shadow_files = []
            if uploaded_files and request.user.has_perm('rag.add_document'):
                for f in uploaded_files:
                    path = default_storage.save(f'shadow_files/{f.name}', f)
                    shadow_files.append({'name': f.name, 'path': path})
                    
            if shadow_files: data['_shadow_files'] = shadow_files
            summary = f"Asistan Güncelleme Talebi: '{gem.name}'"
            create_shadow_request_and_notify(request.user, 'UPDATE', Gem, gem.id, data, summary)
            return send_ajax_response(request, "Asistanı güncelleme talebiniz onaya gönderildi.", 'backoffice:gem_list')
            
    return redirect('backoffice:gem_list')

@user_passes_test(has_perm_or_is_admin('gems.view_gem'))
@require_POST
def gem_delete(request, gem_id):
    gem = get_object_or_404(Gem, id=gem_id)
    if request.user.role == 'admin':
        gem.delete()
        return send_ajax_response(request, "Asistan silindi.", 'backoffice:gem_list')
    else:
        create_shadow_request_and_notify(request.user, 'DELETE', Gem, gem.id, {}, f"Asistan Silme Talebi: '{gem.name}'")
        return send_ajax_response(request, "Asistan silme talebi onaya gönderildi.", 'backoffice:gem_list', pending=True)


# ==========================================
# RAG VE QA İŞLEMLERİ
# ==========================================
@user_passes_test(has_perm_or_is_admin('rag.view_qapair'))
def qa_list(request):
    gems = Gem.objects.prefetch_related('qa_pairs', 'documents').all().order_by('name')
    documents = Document.objects.select_related('gem', 'uploaded_by').all().order_by('-id')
    
    total_docs = documents.count()
    total_qa = QAPair.objects.count()
    total_chunks = sum([getattr(d, 'chunk_count', 0) for d in documents]) 
    
    progress_dir = os.path.join(settings.BASE_DIR, 'rag_progress')
    for doc in documents:
        doc.progress_percent = None
        doc.progress_text = None
        progress_file = os.path.join(progress_dir, f'qa_progress_doc_{doc.id}.json')
        if os.path.exists(progress_file):
            try:
                with open(progress_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    last_index = data.get('last_chunk_index', 0)
                    total = data.get('total_chunks', 1) 
                    percent = int((last_index / total) * 100) if total > 0 else 0
                    doc.progress_percent = min(percent, 100)
                    doc.progress_text = f"{last_index}/{total} Parça"
            except: pass
    
    return render(request, 'backoffice/rag/qa_list.html', {
        'gems': gems, 'documents': documents, 'total_docs': total_docs, 
        'total_qa': total_qa, 'total_chunks': total_chunks
    })

@user_passes_test(has_perm_or_is_admin('rag.view_qapair'))
def qa_add(request):
    if request.method == 'POST':
        data = {'gem_id': request.POST.get('gem_id'), 'question': request.POST.get('question'), 'answer': request.POST.get('answer')}
        if request.user.role == 'admin':
            gem = get_object_or_404(Gem, id=data['gem_id'])
            QAPair.objects.create(gem=gem, question=data['question'], answer=data['answer'])
            return send_ajax_response(request, "Soru-cevap eklendi.", 'backoffice:qa_list')
        else:
            create_shadow_request_and_notify(request.user, 'CREATE', QAPair, None, data, f"Yeni Soru-Cevap (Gem ID: {data['gem_id']})")
            return send_ajax_response(request, "Soru-cevap ekleme talebi onaya gönderildi.", 'backoffice:qa_list')
    return redirect('backoffice:qa_list')

@user_passes_test(has_perm_or_is_admin('rag.view_qapair'))
def qa_edit(request, qa_id):
    qa = get_object_or_404(QAPair, id=qa_id)
    if request.method == 'POST':
        data = {'question': request.POST.get('question'), 'answer': request.POST.get('answer')}
        if request.user.role == 'admin':
            qa.question = data['question']
            qa.answer = data['answer']
            qa.save()
            return send_ajax_response(request, "Soru-cevap güncellendi.", 'backoffice:qa_list')
        else:
            create_shadow_request_and_notify(request.user, 'UPDATE', QAPair, qa.id, data, "Soru-Cevap Güncelleme Talebi")
            return send_ajax_response(request, "Soru-cevap düzenleme talebi onaya gönderildi.", 'backoffice:qa_list')
    return redirect('backoffice:qa_list')

@user_passes_test(has_perm_or_is_admin('rag.view_qapair'))
@require_POST
def qa_delete(request, qa_id):
    qa = get_object_or_404(QAPair, id=qa_id)
    if request.user.role == 'admin':
        qa.delete()
        return send_ajax_response(request, "Soru-cevap silindi.", 'backoffice:qa_list')
    else:
        create_shadow_request_and_notify(request.user, 'DELETE', QAPair, qa.id, {}, "Soru-Cevap Silme Talebi")
        return send_ajax_response(request, "Soru-cevap silme talebi onaya gönderildi.", 'backoffice:qa_list', pending=True)

@user_passes_test(has_perm_or_is_admin('rag.view_qapair'))
def qa_bulk_delete(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            item_ids = data.get('ids', [])
            if not item_ids:
                return JsonResponse({'status': 'error', 'message': 'Silmek için hiçbir veri seçmediniz.'})
            
            if request.user.role == 'admin':
                deleted_count, _ = QAPair.objects.filter(id__in=item_ids).delete()
                return JsonResponse({'status': 'success', 'message': f'{deleted_count} adet soru-cevap başarıyla silindi.'})
            else:
                count = 0
                for q_id in item_ids:
                    qa = QAPair.objects.filter(id=q_id).first()
                    if qa:
                        create_shadow_request_and_notify(request.user, 'DELETE', QAPair, qa.id, {}, "Soru-Cevap Silme Talebi (Toplu)")
                        count += 1
                return JsonResponse({'status': 'success', 'message': f'{count} adet soru-cevap için silme talebi onaya gönderildi.'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'Sistem Hatası: {str(e)}'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek türü.'})

@user_passes_test(has_perm_or_is_admin('rag.add_document')) 
@require_POST
def document_delete(request, doc_id):
    doc = get_object_or_404(Document, id=doc_id)
    if request.user.role != 'admin':
        create_shadow_request_and_notify(request.user, 'DELETE', Document, doc.id, {}, "Belge Silme Talebi")
        return send_ajax_response(request, "Belge silme talebi onaya gönderildi.", 'backoffice:qa_list', pending=True)
    doc.delete()
    return send_ajax_response(request, "Belge ve ilerleme dosyaları silindi.", 'backoffice:qa_list')

@user_passes_test(has_perm_or_is_admin('rag.add_document')) 
@require_POST
def generate_dataset_view(request, doc_id):
    success, msg = training_service.start_qa_generation(doc_id)
    return send_ajax_response(request, msg, 'backoffice:qa_list', is_error=not success)

@user_passes_test(has_perm_or_is_admin('rag.view_document'))
def document_preview_ajax(request, doc_id):
    doc = get_object_or_404(Document, id=doc_id)
    content = doc.extracted_text if doc.extracted_text else "Bu belgeden henüz metin çıkarılmamış veya belge boş."
    return JsonResponse({'status': 'success', 'filename': doc.original_filename, 'content': content[:50000]})


# ==========================================
# PROMPT YÖNETİMİ
# ==========================================
@login_required
def prompt_list_view(request):
    if request.user.role not in ['admin', 'developer'] and not request.user.is_superuser:
        messages.error(request, "Bu sayfayı görüntüleme yetkiniz yok.")
        return redirect('chats:chat_room')
    prompts = PromptTemplate.objects.all().order_by('-created_at')
    return render(request, 'backoffice/prompts/prompt_list.html', {'prompts': prompts})

@login_required
def prompt_create_view(request):
    if request.user.role not in ['admin', 'developer'] and not request.user.is_superuser: return redirect('chats:chat_room')
    if request.method == 'POST':
        title = request.POST.get('title', '').strip()
        content = request.POST.get('content', '').strip()
        icon = request.POST.get('icon', 'fa-solid fa-bolt')
        is_active = request.POST.get('is_active') == 'on'
        if title and content:
            PromptTemplate.objects.create(title=title, content=content, icon=icon, is_active=is_active)
            messages.success(request, "Yeni prompt şablonu oluşturuldu.")
            return redirect('backoffice:prompt_list')
        else: messages.error(request, "Başlık ve İçerik zorunludur.")
    return render(request, 'backoffice/prompts/prompt_form.html', {'is_edit': False})

@login_required
def prompt_edit_view(request, pk):
    if request.user.role not in ['admin', 'developer'] and not request.user.is_superuser: return redirect('chats:chat_room')
    prompt = get_object_or_404(PromptTemplate, pk=pk)
    if request.method == 'POST':
        prompt.title = request.POST.get('title', '').strip()
        prompt.content = request.POST.get('content', '').strip()
        prompt.icon = request.POST.get('icon', 'fa-solid fa-bolt')
        prompt.is_active = request.POST.get('is_active') == 'on'
        if prompt.title and prompt.content:
            prompt.save()
            messages.success(request, "Prompt şablonu güncellendi.")
            return redirect('backoffice:prompt_list')
        else: messages.error(request, "Başlık ve İçerik zorunludur.")
    return render(request, 'backoffice/prompts/prompt_form.html', {'prompt': prompt, 'is_edit': True})

@login_required
@require_POST
def prompt_delete_view(request, pk):
    if request.user.role not in ['admin', 'developer'] and not request.user.is_superuser: return redirect('chats:chat_room')
    prompt = get_object_or_404(PromptTemplate, pk=pk)
    prompt.delete()
    return send_ajax_response(request, "Şablon silindi.", "backoffice:prompt_list")


# ==========================================
# KÜTÜPHANE VE KULLANICI DOSYALARI
# ==========================================
@user_passes_test(has_perm_or_is_admin('bookcase.view_userfile'))
def backoffice_library_list(request):
    files = UserFile.objects.select_related('user', 'user__department', 'chat_session').all().order_by('-uploaded_at')
    return render(request, 'backoffice/bookcase/file_list.html', {'files': files})

# ==========================================
# SOHBET KAYITLARI (BACKOFFICE)
# ==========================================
@user_passes_test(has_perm_or_is_admin('chats.view_chatsession'))
def chat_list(request):
    chats = ChatSession.objects.select_related('user', 'user__department', 'gem').prefetch_related('messages').all().order_by('user__department__name', 'user__username', '-created_at')
    return render(request, 'backoffice/chats/chat_list.html', {'chats': chats})

@user_passes_test(is_admin)
@require_POST
def chat_delete(request, chat_id):
    chat = get_object_or_404(ChatSession, id=chat_id)
    chat.delete()
    return send_ajax_response(request, "Sohbet silindi.", 'backoffice:chat_list')
