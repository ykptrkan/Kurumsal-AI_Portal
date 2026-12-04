from django.views.decorators.http import require_POST
# backoffice/views/support_views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import user_passes_test
from django.http import JsonResponse

from support.models import Ticket
from backoffice.models import Notification
from .common_views import send_ajax_response, has_perm_or_is_admin, is_admin, is_backoffice_user

# ==========================================
# DESTEK TALEPLERİ (TICKETS)
# ==========================================
@user_passes_test(has_perm_or_is_admin('support.view_ticket'))
def ticket_list(request):
    open_ticket_id = request.GET.get('open_ticket')
    if open_ticket_id:
        Ticket.objects.filter(id=open_ticket_id).update(is_read=True)
        
    tickets = Ticket.objects.all().order_by('-created_at')
    return render(request, 'backoffice/support/ticket_list.html', {'tickets': tickets})

@user_passes_test(is_admin)
def ticket_update(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    if request.method == 'POST':
        ticket.status = request.POST.get('status')
        ticket.save()
        return send_ajax_response(request, "Talep durumu güncellendi.", 'backoffice:ticket_list')
    return redirect('backoffice:ticket_list')

@user_passes_test(is_admin)
@require_POST
def ticket_delete(request, ticket_id):
    ticket = get_object_or_404(Ticket, id=ticket_id)
    ticket.delete()
    return send_ajax_response(request, "Destek talebi silindi.", 'backoffice:ticket_list')


# ==========================================
# BİLDİRİM MERKEZİ (NOTIFICATIONS)
# ==========================================
@user_passes_test(is_backoffice_user)
def notification_list(request):
    notifications = request.user.notifications.all().order_by('-created_at')
    unread_notif_count = notifications.filter(is_read=False).count()
    return render(request, 'backoffice/support/notification_list.html', {
        'notifications': notifications,
        'unread_notif_count': unread_notif_count,
    })

@user_passes_test(is_backoffice_user)
def notification_click_redirect(request, pk):
    """ Zil menüsünden bir bildirime tıklandığında çalışır ve yönlendirme yapar. """
    notif = Notification.objects.filter(pk=pk, user=request.user).first()
    
    if not notif:
        return redirect('backoffice:notification_list')
        
    if not notif.is_read:
        notif.is_read = True
        notif.save()
        
    if notif.url:
        return redirect(notif.url)
    return redirect('backoffice:notification_list')

@user_passes_test(is_backoffice_user)
def mark_notification_read_ajax(request, pk):
    if request.method == 'POST':
        notif = get_object_or_404(Notification, pk=pk, user=request.user)
        notif.is_read = True
        notif.save()
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@user_passes_test(is_backoffice_user)
def mark_all_notifications_read_ajax(request):
    if request.method == 'POST':
        request.user.notifications.filter(is_read=False).update(is_read=True)
        return JsonResponse({'status': 'success'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@user_passes_test(is_backoffice_user)
def notification_delete(request, pk):
    if request.method == 'POST':
        notif = Notification.objects.filter(id=pk, user=request.user).first()
        if notif:
            notif.delete()
            return JsonResponse({'status': 'success', 'message': 'Bildirim kalıcı olarak silindi.'})
        return JsonResponse({'status': 'error', 'message': 'Bildirim zaten silinmiş.'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)

@user_passes_test(is_backoffice_user)
def notification_delete_all(request):
    if request.method == 'POST':
        read_notifs = request.user.notifications.filter(is_read=True)
        count = read_notifs.count()
        if count == 0:
            return JsonResponse({'status': 'error', 'message': 'Silinecek okunmuş bildirim bulunmuyor.'})
        
        read_notifs.delete()
        return JsonResponse({'status': 'success', 'message': f'{count} adet okunan bildirim başarıyla silindi.'})
    return JsonResponse({'status': 'error', 'message': 'Geçersiz istek.'}, status=400)