# backoffice/views/__init__.py

# ==========================================
# 1. ORTAK YARDIMCILAR (COMMON)
# ==========================================
from .common_views import (
    send_ajax_response, 
    is_admin, 
    is_developer, 
    is_backoffice_user, 
    has_perm_or_is_admin
)

# ==========================================
# 2. DASHBOARD
# ==========================================
from .dashboard_views import dashboard

# ==========================================
# 3. HESAPLAR VE YETKİLER (ACCOUNTS)
# ==========================================
from .account_views import (
    user_list, user_add, user_edit, user_delete,
    department_list, department_add, department_edit, department_delete,
    permission_manager
)

# ==========================================
# 4. YAPAY ZEKA VE SOHBETLER (AI & CHATS)
# ==========================================
from .ai_views import (
    # Asistan (Gem) Yönetimi
    gem_list, gem_add, gem_edit, gem_delete,
    
    # RAG ve Soru-Cevap (QA)
    qa_list, qa_add, qa_edit, qa_delete, qa_bulk_delete,
    document_delete, generate_dataset_view, document_preview_ajax,
    
    # Prompt Şablonları
    prompt_list_view, prompt_create_view, prompt_edit_view, prompt_delete_view,
    
    # Kütüphane ve Sohbet Kayıtları
    backoffice_library_list, chat_list, chat_delete,
    
    # Yardımcı Servisler
    create_shadow_request_and_notify
)

# ==========================================
# 5. DESTEK VE BİLDİRİMLER (SUPPORT)
# ==========================================
from .support_views import (
    # Biletler (Tickets)
    ticket_list, ticket_update, ticket_delete,
    
    # Bildirim Yönetimi
    notification_list, notification_click_redirect,
    mark_notification_read_ajax, mark_all_notifications_read_ajax,
    notification_delete, notification_delete_all
)

# ==========================================
# 6. SİSTEM, AYARLAR VE ONAY MERKEZİ (SYSTEM)
# ==========================================
from .system_views import (
    # Loglar ve Hatalar
    system_log_list, user_log_list, system_errors_view, resolve_error_ajax, retry_task_ajax,
    
    # Site Ayarları, Tema ve Font
    site_settings_view,
    theme_list, theme_create, theme_update, theme_delete,
    font_list, font_create, font_update, font_delete,
    
    # Toplu Veri Aktarımı (Bulk Import)
    bulk_import_list, bulk_import_approve, bulk_import_delete,
    
    # Admin Onay Merkezi
    review_requests
)