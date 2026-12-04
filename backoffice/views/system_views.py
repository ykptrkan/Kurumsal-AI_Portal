from django.views.decorators.http import require_POST
import logging
from django.db import transaction
# backoffice/views/system_views.py
import json
import os
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test, login_required
from django.http import JsonResponse
from django.core.files.storage import default_storage
from django.conf import settings
from django.contrib import messages

from config_manager.models import Theme, Font, SiteConfig
from backoffice.models import SystemLog, ErrorLog, BulkImportTask, ShadowRequest
from backoffice.forms import ThemeForm, FontForm, SiteConfigForm
from backoffice.import_service import start_bulk_import_thread
from accounts.models import Department, CustomUser
import threading
from django.core.files import File
from gems.models import Gem
from rag.models import Document
from .ai_views import process_direct_documents_in_background

from .common_views import send_ajax_response, has_perm_or_is_admin, is_admin, is_backoffice_user
from .ai_views import create_shadow_request_and_notify # Gölge onay servisini AI views'dan alıyoruz

# ==========================================
# YARDIMCI DOSYA MOTORU
# ==========================================
def handle_physical_file_save(uploaded_file, subfolder):
    """Admin için dosyayı doğrudan static klasörüne kaydeder."""
    target_dir = os.path.join(settings.BASE_DIR, 'static', subfolder)
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, uploaded_file.name)
    with open(file_path, 'wb+') as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)
    return True

# ==========================================
# LOGLAR VE SİSTEM HATALARI
# ==========================================
@user_passes_test(is_admin)
def system_log_list(request):
    logs = SystemLog.objects.select_related('developer', 'admin_reviewer').all()
    return render(request, 'backoffice/system/system_log_list.html', {'logs': logs})

@user_passes_test(lambda u: getattr(u, 'role', '') == 'admin' or u.is_superuser)
def user_log_list(request):
    departments = Department.objects.prefetch_related('users', 'users__activity_logs').all().order_by('name')
    independent_users = CustomUser.objects.filter(department__isnull=True).prefetch_related('activity_logs')
    return render(request, 'backoffice/system/user_log_list.html', {'departments': departments, 'independent_users': independent_users})

@login_required
def system_errors_view(request):
    if not (request.user.is_superuser or request.user.role in ['admin', 'developer']):
        return render(request, 'errors/403.html', status=403)
    errors = ErrorLog.objects.all().order_by('-created_at')
    return render(request, 'backoffice/system/error_logs.html', {'errors': errors})

@login_required
def resolve_error_ajax(request, log_id):
    if request.method == 'POST':
        if not (request.user.is_superuser or request.user.role in ['admin', 'developer']):
            return JsonResponse({'status': 'error', 'message': 'Yetkisiz işlem.'}, status=403)
        error_log = get_object_or_404(ErrorLog, id=log_id)
        error_log.is_resolved = True
        error_log.save()
        return JsonResponse({'status': 'success', 'message': 'Hata başarıyla çözüldü olarak işaretlendi.'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@login_required
def retry_task_ajax(request, log_id):
    if request.method == 'POST':
        if not (request.user.is_superuser or request.user.role in ['admin', 'developer']):
            return JsonResponse({'status': 'error', 'message': 'Yetkisiz işlem.'}, status=403)
        error_log = get_object_or_404(ErrorLog, id=log_id)
        if not error_log.task_name:
            return JsonResponse({'status': 'error', 'message': 'Bu hata bir arkaplan görevi değil, tekrar başlatılamaz.'})
        try:
            if error_log.task_name == "rag.tasks.generate_qa_from_document_task":
                from rag.tasks import generate_qa_from_document_task
                doc_id = error_log.task_args.get('document_id')
                if doc_id:
                    generate_qa_from_document_task.delay(doc_id)
                    error_log.is_resolved = True
                    error_log.save()
                    return JsonResponse({'status': 'success', 'message': 'Görev Celery kuyruğuna eklendi!'})
            return JsonResponse({'status': 'error', 'message': 'Bilinmeyen görev tipi.'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': f'Yeniden başlatma başarısız: {str(e)}'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

# ==========================================
# SİTE AYARLARI, TEMA VE FONTLAR
# ==========================================
@login_required
def site_settings_view(request):
    if request.user.role not in ['admin', 'developer'] and not request.user.is_superuser:
        messages.error(request, "Bu sayfaya erişim yetkiniz yok.")
        return redirect('backoffice:dashboard')

    site_config = SiteConfig.load()
    if request.method == 'POST':
        form = SiteConfigForm(request.POST, request.FILES, instance=site_config)
        if form.is_valid():
            form.save()
            messages.success(request, "Site ayarları başarıyla güncellendi.")
            return redirect('backoffice:site_settings')
        else: messages.error(request, "Lütfen formdaki hataları kontrol edin.")
    else: form = SiteConfigForm(instance=site_config)
    return render(request, 'backoffice/config/site_settings.html', {'form': form, 'site_config': site_config})

@user_passes_test(is_backoffice_user)
def theme_list(request):
    themes = Theme.objects.all().order_by('name')
    return render(request, 'backoffice/config/theme_list.html', {'themes': themes})

@user_passes_test(is_backoffice_user)
def theme_create(request):
    if request.method == 'POST':
        form = ThemeForm(request.POST)
        uploaded_file = request.FILES.get('upload_file')
        if form.is_valid():
            data = form.cleaned_data
            if request.user.role == 'admin':
                if uploaded_file: handle_physical_file_save(uploaded_file, 'themes')
                form.save()
                return send_ajax_response(request, "Tema başarıyla eklendi.", 'backoffice:theme_list')
            else:
                shadow_files = []
                if uploaded_file:
                    path = default_storage.save(f'shadow_files/{uploaded_file.name}', uploaded_file)
                    shadow_files.append({'name': uploaded_file.name, 'path': path})
                    data['_shadow_files'] = shadow_files
                create_shadow_request_and_notify(request.user, 'CREATE', Theme, None, data, f"Yeni Tema: {data['name']}")
                return send_ajax_response(request, "Tema ekleme talebi onaya gönderildi.", 'backoffice:theme_list')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return send_ajax_response(request, form.errors.as_text(), 'backoffice:theme_list', is_error=True)
    else: form = ThemeForm()
    return render(request, 'backoffice/config/theme_form.html', {'form': form, 'title': 'Yeni Tema Ekle'})

@user_passes_test(is_backoffice_user)
def theme_update(request, pk):
    theme = get_object_or_404(Theme, pk=pk)
    if request.method == 'POST':
        form = ThemeForm(request.POST, instance=theme)
        uploaded_file = request.FILES.get('upload_file')
        if form.is_valid():
            data = form.cleaned_data
            if request.user.role == 'admin':
                if uploaded_file: handle_physical_file_save(uploaded_file, 'themes')
                form.save()
                return send_ajax_response(request, "Tema güncellendi.", 'backoffice:theme_list')
            else:
                shadow_files = []
                if uploaded_file:
                    path = default_storage.save(f'shadow_files/{uploaded_file.name}', uploaded_file)
                    shadow_files.append({'name': uploaded_file.name, 'path': path})
                    data['_shadow_files'] = shadow_files
                create_shadow_request_and_notify(request.user, 'UPDATE', Theme, theme.id, data, f"Tema Güncelleme: {theme.name}")
                return send_ajax_response(request, "Tema güncelleme talebi onaya gönderildi.", 'backoffice:theme_list')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return send_ajax_response(request, form.errors.as_text(), 'backoffice:theme_list', is_error=True)
    else: form = ThemeForm(instance=theme)
    return render(request, 'backoffice/config/theme_form.html', {'form': form, 'title': 'Temayı Düzenle'})

@user_passes_test(is_backoffice_user)
@require_POST
def theme_delete(request, pk):
    theme = get_object_or_404(Theme, id=pk)
    if request.user.role == 'admin':
        theme.delete()
        return send_ajax_response(request, "Tema silindi.", 'backoffice:theme_list')
    else:
        create_shadow_request_and_notify(request.user, 'DELETE', Theme, theme.id, {}, f"Tema Silme: {theme.name}")
        return send_ajax_response(request, "Tema silme talebi onaya gönderildi.", 'backoffice:theme_list', pending=True)

@user_passes_test(is_backoffice_user)
def font_list(request):
    fonts = Font.objects.all().order_by('name')
    return render(request, 'backoffice/config/font_list.html', {'fonts': fonts})

@user_passes_test(is_backoffice_user)
def font_create(request):
    if request.method == 'POST':
        form = FontForm(request.POST)
        uploaded_file = request.FILES.get('upload_file')
        if form.is_valid():
            data = form.cleaned_data
            if request.user.role == 'admin':
                if uploaded_file: handle_physical_file_save(uploaded_file, 'fonts')
                form.save()
                return send_ajax_response(request, "Font başarıyla eklendi.", 'backoffice:font_list')
            else:
                shadow_files = []
                if uploaded_file:
                    path = default_storage.save(f'shadow_files/{uploaded_file.name}', uploaded_file)
                    shadow_files.append({'name': uploaded_file.name, 'path': path})
                    data['_shadow_files'] = shadow_files
                create_shadow_request_and_notify(request.user, 'CREATE', Font, None, data, f"Yeni Font: {data['name']}")
                return send_ajax_response(request, "Font ekleme talebi onaya gönderildi.", 'backoffice:font_list')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return send_ajax_response(request, form.errors.as_text(), 'backoffice:font_list', is_error=True)
    else: form = FontForm()
    return render(request, 'backoffice/config/font_form.html', {'form': form, 'title': 'Yeni Font Ekle'})

@user_passes_test(is_backoffice_user)
def font_update(request, pk):
    font = get_object_or_404(Font, pk=pk)
    if request.method == 'POST':
        form = FontForm(request.POST, instance=font)
        uploaded_file = request.FILES.get('upload_file')
        if form.is_valid():
            data = form.cleaned_data
            if request.user.role == 'admin':
                if uploaded_file: handle_physical_file_save(uploaded_file, 'fonts')
                form.save()
                return send_ajax_response(request, "Font güncellendi.", 'backoffice:font_list')
            else:
                shadow_files = []
                if uploaded_file:
                    path = default_storage.save(f'shadow_files/{uploaded_file.name}', uploaded_file)
                    shadow_files.append({'name': uploaded_file.name, 'path': path})
                    data['_shadow_files'] = shadow_files
                create_shadow_request_and_notify(request.user, 'UPDATE', Font, font.id, data, f"Font Güncelleme: {font.name}")
                return send_ajax_response(request, "Font güncelleme talebi onaya gönderildi.", 'backoffice:font_list')
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return send_ajax_response(request, form.errors.as_text(), 'backoffice:font_list', is_error=True)
    else: form = FontForm(instance=font)
    return render(request, 'backoffice/config/font_form.html', {'form': form, 'title': 'Fontu Düzenle'})

@user_passes_test(is_backoffice_user)
@require_POST
def font_delete(request, pk):
    font = get_object_or_404(Font, id=pk)
    if request.user.role == 'admin':
        font.delete()
        return send_ajax_response(request, "Font silindi.", 'backoffice:font_list')
    else:
        create_shadow_request_and_notify(request.user, 'DELETE', Font, font.id, {}, f"Font Silme: {font.name}")
        return send_ajax_response(request, "Font silme talebi onaya gönderildi.", 'backoffice:font_list', pending=True)

# ==========================================
# BULK IMPORT (TOPLU VERİ AKTARIMI)
# ==========================================
@user_passes_test(has_perm_or_is_admin('backoffice.add_bulkimporttask'))
def bulk_import_list(request):
    if request.method == 'POST':
        target_model = request.POST.get('target_model')
        uploaded_file = request.FILES.get('file')
        if not target_model or not uploaded_file:
            return send_ajax_response(request, "Lütfen bir tablo seçin ve dosya yükleyin.", 'backoffice:bulk_import_list', is_error=True)
        task = BulkImportTask.objects.create(uploaded_by=request.user, target_model=target_model, file=uploaded_file)
        if request.user.role == 'admin':
            start_bulk_import_thread(task.id)
            return send_ajax_response(request, "Dosya alındı! Arka planda işleniyor.", 'backoffice:bulk_import_list')
        else:
            return send_ajax_response(request, "Yüklendi. Admin onayından sonra işlenecektir.", 'backoffice:bulk_import_list')
    imports = BulkImportTask.objects.select_related('uploaded_by').all().order_by('-created_at')
    return render(request, 'backoffice/system/import_list.html', {'imports': imports})

@user_passes_test(is_admin)
@require_POST
def bulk_import_approve(request, task_id):
    task = get_object_or_404(BulkImportTask, id=task_id)
    if task.status == 'PENDING_APPROVAL':
        start_bulk_import_thread(task.id)
        return send_ajax_response(request, "Toplu yükleme onaylandı ve başlatıldı.", 'backoffice:bulk_import_list', reload=True)
    return send_ajax_response(request, "Bu işlem başlatılamaz.", 'backoffice:bulk_import_list', is_error=True)

@user_passes_test(is_admin)
@require_POST
def bulk_import_delete(request, task_id):
    task = get_object_or_404(BulkImportTask, id=task_id)
    if task.file: task.file.delete(save=False)
    task.delete()
    return send_ajax_response(request, "Toplu yükleme kaydı silindi.", 'backoffice:bulk_import_list')


# ==========================================
# ADMİN ONAY MERKEZİ VE MOTORU
# ==========================================
def apply_approval(shadow_req):
    """Çağıran, talebi transaction/select_for_update ile kilitler."""
    model_class = shadow_req.content_type.model_class()
    developer = shadow_req.developer
    data = dict(shadow_req.data or {})
    shadow_files = data.pop('_shadow_files', [])
    data.pop('summary_text', None)
    relations = {name: data.pop('_' + name, None) for name in
                 ('departments', 'allowed_users', 'blocked_users', 'specific_agents')}
    shadow_req.data = data
    doc_ids = []
    for sf in shadow_files:
        if not default_storage.exists(sf['path']):
            raise ValueError("Onay dosyası bulunamadı; talebi yeniden oluşturun.")
    if model_class in (Theme, Font):
        subfolder = 'themes' if model_class == Theme else 'fonts'
        for sf in shadow_files:
            target = os.path.join(settings.BASE_DIR, 'static', subfolder, os.path.basename(sf['name']))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with default_storage.open(sf['path']) as source, open(target, 'wb') as destination:
                for chunk in source.chunks():
                    destination.write(chunk)
    instance = shadow_req.apply_and_delete()
    if isinstance(instance, Gem) and instance.pk:
        for name, ids in relations.items():
            if ids is not None:
                getattr(instance, name).set([] if name == 'specific_agents' and instance.is_global_agent else ids)
        for sf in shadow_files:
            with default_storage.open(sf['path']) as source:
                name = os.path.basename(sf['name'])
                doc = Document(gem=instance, original_filename=name,
                               file_type=name.rsplit('.', 1)[-1].lower(), uploaded_by=developer)
                doc.file.save(name, File(source))
                doc_ids.append(doc.pk)
    for sf in shadow_files:
        transaction.on_commit(lambda path=sf['path']: default_storage.delete(path), robust=True)
    if doc_ids:
        transaction.on_commit(lambda: threading.Thread(
            target=process_direct_documents_in_background, args=(doc_ids,), daemon=True).start())


@user_passes_test(is_admin)
def review_requests(request):
    pending_requests = ShadowRequest.objects.all().order_by('-created_at')

    if request.method == 'POST':
        if request.content_type == 'application/json':
            data = json.loads(request.body)
            req_id = data.get('request_id')
            action = data.get('review_action')
        else:
            req_id = request.POST.get('request_id')
            action = request.POST.get('review_action') 
            
        shadow_req = get_object_or_404(ShadowRequest, id=req_id)
        
        if action == 'APPROVE':
            try:
                with transaction.atomic():
                    locked = ShadowRequest.objects.select_for_update().get(pk=req_id)
                    payload = dict(locked.data or {})
                    target_table, developer = locked.content_type.model, locked.developer
                    apply_approval(locked)
                    SystemLog.objects.create(action_type='APPROVE', target_table=target_table,
                        developer=developer, admin_reviewer=request.user,
                        summary=f"Onaylandı: {payload.get('summary_text', 'Değişiklik')}", payload_data=payload)
            except ShadowRequest.DoesNotExist:
                return send_ajax_response(request, "Talep zaten işlenmiş.", 'backoffice:review_requests', is_error=True)
            except Exception:
                logging.getLogger(__name__).exception("Onay uygulanamadı: %s", req_id)
                return send_ajax_response(request, "Onay uygulanamadı. Talep korundu; bilgileri ve dosyaları kontrol edin.",
                                          'backoffice:review_requests', is_error=True)
            return send_ajax_response(request, "Talep uygulandı. Eklenen belgeler arka planda işleniyor." if payload.get('_shadow_files')
                                      else "Talep uygulandı.", 'backoffice:review_requests')

        elif action == 'REJECT':
            with transaction.atomic():
                shadow_req = get_object_or_404(ShadowRequest.objects.select_for_update(), pk=req_id)
                payload = shadow_req.data or {}
                SystemLog.objects.create(
                    action_type='REJECT', target_table=shadow_req.content_type.model,
                    developer=shadow_req.developer, admin_reviewer=request.user,
                    summary=f"Reddedildi: {payload.get('summary_text', 'Değişiklik')}", payload_data=payload)
                for sf in payload.get('_shadow_files', []):
                    transaction.on_commit(lambda path=sf['path']: default_storage.delete(path), robust=True)
                shadow_req.delete()
            return send_ajax_response(request, "Talep reddedildi ve temizlendi.", 'backoffice:review_requests')
        return send_ajax_response(request, "Geçersiz onay işlemi.", 'backoffice:review_requests', is_error=True)

    return render(request, 'backoffice/support/review_list.html', {'requests': pending_requests})