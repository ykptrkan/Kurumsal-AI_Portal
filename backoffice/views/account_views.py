from django.contrib.auth import update_session_auth_hash
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.views.decorators.http import require_POST
# backoffice/views/account_views.py
import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.models import Permission

from accounts.models import CustomUser, Department
from .common_views import is_admin, send_ajax_response

@user_passes_test(is_admin)
def user_list(request):
    users = CustomUser.objects.select_related('department').all().order_by('-date_joined')
    departments = Department.objects.all()
    return render(request, 'backoffice/accounts/user_list.html', {'users': users, 'departments': departments})

@user_passes_test(is_admin)
def user_add(request):
    if request.method == 'POST':
        data = {
            'username': request.POST.get('username'), 'email': request.POST.get('email'),
            'password': request.POST.get('password'), 'department_id': request.POST.get('department'),
            'is_active': request.POST.get('is_active') == 'on', 'role': request.POST.get('role', 'user')
        }
        if not data['password']:
            return send_ajax_response(request, "Yeni kullanıcı için parola zorunludur.", 'backoffice:user_list', is_error=True)
        try:
            user_obj = CustomUser(username=(data['username'] or '').strip(), email=data['email'] or '',
                department_id=data['department_id'] or None, is_active=data['is_active'], role=data['role'])
            user_obj.set_password(data['password'])
            user_obj.full_clean()
            with transaction.atomic():
                user_obj.save()
            return send_ajax_response(request, f"'{user_obj.username}' kullanıcısı eklendi.", 'backoffice:user_list')
        except ValidationError as exc:
            return send_ajax_response(request, ' '.join(exc.messages), 'backoffice:user_list', is_error=True)
        except IntegrityError:
            return send_ajax_response(request, "Bu kullanıcı adı zaten kullanılıyor.", 'backoffice:user_list', is_error=True)
    return redirect('backoffice:user_list')

@user_passes_test(is_admin)
def user_edit(request, user_id):
    user_obj = get_object_or_404(CustomUser, id=user_id)
    if request.method == 'POST':
        user_obj.username = request.POST.get('username', '').strip()
        user_obj.email = request.POST.get('email', '')
        dept_id = request.POST.get('department')
        user_obj.department_id = dept_id or None
        user_obj.is_active = request.POST.get('is_active') == 'on'
        user_obj.role = request.POST.get('role', user_obj.role)
        password = request.POST.get('password')
        if password: user_obj.set_password(password)
        if user_obj.pk == request.user.pk and (not user_obj.is_active or user_obj.role != 'admin'):
            return send_ajax_response(request, "Kendi yönetici yetkinizi veya etkinliğinizi kaldıramazsınız.", 'backoffice:user_list', is_error=True)
        try:
            user_obj.full_clean()
            with transaction.atomic():
                user_obj.save()
        except ValidationError as exc:
            return send_ajax_response(request, ' '.join(exc.messages), 'backoffice:user_list', is_error=True)
        except IntegrityError:
            return send_ajax_response(request, "Bu kullanıcı adı zaten kullanılıyor.", 'backoffice:user_list', is_error=True)
        if password and user_obj.pk == request.user.pk:
            update_session_auth_hash(request, user_obj)
        return send_ajax_response(request, f"'{user_obj.username}' güncellendi.", 'backoffice:user_list')
    return redirect('backoffice:user_list')

@user_passes_test(is_admin)
@require_POST
def user_delete(request, user_id):
    user_obj = get_object_or_404(CustomUser, id=user_id)
    if user_obj == request.user:
        return send_ajax_response(request, "Güvenlik İhlali: Kendi hesabınızı silemezsiniz!", 'backoffice:user_list', is_error=True)
    username = user_obj.username
    user_obj.delete()
    return send_ajax_response(request, f"'{username}' silindi.", 'backoffice:user_list')

@user_passes_test(is_admin)
def department_list(request):
    departments = Department.objects.all().order_by('name')
    return render(request, 'backoffice/accounts/department_list.html', {'departments': departments})

@user_passes_test(is_admin)
def department_add(request):
    if request.method == 'POST':
        Department.objects.create(name=request.POST.get('name'), description=request.POST.get('description'))
        return send_ajax_response(request, "Departman eklendi.", 'backoffice:department_list')
    return redirect('backoffice:department_list')

@user_passes_test(is_admin)
def department_edit(request, dept_id):
    dept = get_object_or_404(Department, id=dept_id)
    if request.method == 'POST':
        dept.name = request.POST.get('name')
        dept.description = request.POST.get('description')
        dept.save()
        return send_ajax_response(request, "Departman güncellendi.", 'backoffice:department_list')
    return redirect('backoffice:department_list')

@user_passes_test(is_admin)
@require_POST
def department_delete(request, dept_id):
    dept = get_object_or_404(Department, id=dept_id)
    dept.delete()
    return send_ajax_response(request, "Departman silindi.", 'backoffice:department_list')

@user_passes_test(is_admin)
def permission_manager(request):
    managed_modules = [
        {'id': 'gem', 'name': 'Yapay Zeka Asistanları (Gems)', 'icon': 'fa-robot', 'perm': 'view_gem'},
        {'id': 'qapair', 'name': 'Soru-Cevap Veri Setleri', 'icon': 'fa-database', 'perm': 'view_qapair'},
        {'id': 'document', 'name': 'RAG Belgelerini Görme', 'icon': 'fa-file-pdf', 'perm': 'view_document'},
        {'id': 'add_document', 'name': "Gem'lere Dosya Yükleme (RAG)", 'icon': 'fa-cloud-arrow-up', 'perm': 'add_document'},
        {'id': 'bulkimport', 'name': 'Toplu Veri İçe Aktarma (Excel/JSON)', 'icon': 'fa-file-import', 'perm': 'add_bulkimporttask'},
        {'id': 'chatsession', 'name': 'Sohbet Kayıtları', 'icon': 'fa-comments', 'perm': 'view_chatsession'},
        {'id': 'ticket', 'name': 'Destek Biletleri', 'icon': 'fa-headset', 'perm': 'view_ticket'},
        {'id': 'userfile', 'name': 'Kütüphane / Dosyalar', 'icon': 'fa-folder-open', 'perm': 'view_userfile'},
    ]

    if request.method == 'POST':
        target_user_id = request.POST.get('user_id')
        new_role = request.POST.get('role')
        selected_perms = request.POST.getlist('permissions') 

        user_obj = get_object_or_404(CustomUser, id=target_user_id)
        if user_obj.pk == request.user.pk and new_role != 'admin':
            return send_ajax_response(request, 'Kendi yönetici yetkinizi kaldıramazsınız.', 'backoffice:permission_manager', is_error=True)
        if new_role in ['admin', 'developer', 'user']:
            user_obj.role = new_role
            user_obj.save()

        user_obj.user_permissions.clear()
        for module in managed_modules:
            if module['perm'] in selected_perms:
                perm_obj = Permission.objects.filter(codename=module['perm']).first()
                if perm_obj: user_obj.user_permissions.add(perm_obj)
        
        return send_ajax_response(request, f"'{user_obj.username}' güncellendi.", 'backoffice:permission_manager')

    departments = Department.objects.prefetch_related('users').all()
    users = CustomUser.objects.select_related('department').all().order_by('username')
    user_permissions = {u.id: list(u.user_permissions.values_list('codename', flat=True)) for u in users}

    return render(request, 'backoffice/accounts/permission_manager.html', {
        'departments': departments, 'users': users, 
        'managed_modules': managed_modules, 'user_permissions': json.dumps(user_permissions)
    })