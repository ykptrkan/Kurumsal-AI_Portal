# support/admin.py
from django.contrib import admin
from django.utils.html import format_html
from .models import Ticket

@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    # DÜZELTME BURADA: 'status' alanı list_display içerisine eklendi.
    list_display = ('sender_name', 'sender_email', 'status_badge', 'status', 'created_at')
    
    list_filter = ('status', 'created_at')
    search_fields = ('sender_name', 'sender_email', 'message')
    readonly_fields = ('created_at',)
    
    # Admin listeden çıkmadan (inline olarak) durumu tek tıkla değiştirebilsin:
    list_editable = ('status',)

    def status_badge(self, obj):
        colors = {
            'new': '#ef4444',         # Kırmızı
            'in_progress': '#f59e0b', # Sarı
            'resolved': '#10b981'     # Yeşil
        }
        return format_html(
            '<span style="background: {}; color: white; padding: 4px 10px; border-radius: 8px; font-size: 11px; font-weight: bold;">{}</span>',
            colors.get(obj.status, '#000'), obj.get_status_display()
        )
    status_badge.short_description = "Gösterge"