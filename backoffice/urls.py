# backoffice/urls.py
from django.urls import path
from . import views

app_name = 'backoffice'

urlpatterns = [
    #firma
    path('settings/general/', views.site_settings_view, name='site_settings'),
    # Ana Dashboard
    path('', views.dashboard, name='dashboard'),
    
    # --- ACCOUNTS MODÜLÜ ---
    # Kullanıcılar
    path('users/', views.user_list, name='user_list'),
    path('users/add/', views.user_add, name='user_add'),
    path('users/<int:user_id>/edit/', views.user_edit, name='user_edit'),
    path('users/<int:user_id>/delete/', views.user_delete, name='user_delete'),
    
    # Departmanlar ve İşlemleri 
    path('departments/', views.department_list, name='department_list'),
    path('departments/add/', views.department_add, name='department_add'),
    path('departments/<int:dept_id>/edit/', views.department_edit, name='department_edit'),
    path('departments/<int:dept_id>/delete/', views.department_delete, name='department_delete'),
    
    # --- CHAT MODÜLÜ ---
    path('chats/', views.chat_list, name='chat_list'),
    path('chats/<str:chat_id>/delete/', views.chat_delete, name='chat_delete'),
    
    # --- GEMS MODÜLÜ ---
    path('gems/', views.gem_list, name='gem_list'),
    path('gems/add/', views.gem_add, name='gem_add'),
    path('gems/<int:gem_id>/edit/', views.gem_edit, name='gem_edit'),
    path('gems/<int:gem_id>/delete/', views.gem_delete, name='gem_delete'),
    
    # --- RAG (Belge) İŞLEMLERİ ---
    path('document/<int:doc_id>/delete/', views.document_delete, name='document_delete'),
    path('document/<int:doc_id>/generate-qa/', views.generate_dataset_view, name='generate_dataset_view'),
    path('rag/document/preview/<int:doc_id>/', views.document_preview_ajax, name='document_preview_ajax'),
   
    # --- EĞİTİM VERİLERİ (QA) MODÜLÜ ---
    path('training-data/', views.qa_list, name='qa_list'),
    path('training-data/add/', views.qa_add, name='qa_add'),
    path('training-data/edit/<int:qa_id>/', views.qa_edit, name='qa_edit'),
    path('training-data/delete/<int:qa_id>/', views.qa_delete, name='qa_delete'),
    path('training-data/bulk-delete/', views.qa_bulk_delete, name='qa_bulk_delete'),
    
    # --- SUPPORT MODÜLÜ ---
    path('tickets/', views.ticket_list, name='ticket_list'),
    path('tickets/<int:ticket_id>/update/', views.ticket_update, name='ticket_update'),
    path('tickets/<int:ticket_id>/delete/', views.ticket_delete, name='ticket_delete'),

    # --- ARAYÜZ YÖNETİMİ (TEMA VE FONT) MODÜLÜ ---
    # Temalar
    path('themes/', views.theme_list, name='theme_list'),
    path('themes/add/', views.theme_create, name='theme_create'),
    path('themes/<int:pk>/edit/', views.theme_update, name='theme_update'),
    path('themes/<int:pk>/delete/', views.theme_delete, name='theme_delete'),
    
    # Fontlar
    path('fonts/', views.font_list, name='font_list'),
    path('fonts/add/', views.font_create, name='font_create'),
    path('fonts/<int:pk>/edit/', views.font_update, name='font_update'),
    path('fonts/<int:pk>/delete/', views.font_delete, name='font_delete'),

    # Kitaplık
    path('library/', views.backoffice_library_list, name='library_list'),

    # --- YETKİ, ONAY VE LOG (AUDIT) MERKEZİ ---
    path('permissions/', views.permission_manager, name='permission_manager'),
    path('review-requests/', views.review_requests, name='review_requests'),
    path('system-logs/', views.system_log_list, name='system_log_list'),
    path('user-logs/', views.user_log_list, name='user_log_list'),

    # --- TOPLU İÇE AKTARMA (BULK IMPORT) ---
    path('imports/', views.bulk_import_list, name='bulk_import_list'),
    path('imports/<int:task_id>/approve/', views.bulk_import_approve, name='bulk_import_approve'),
    path('imports/<int:task_id>/delete/', views.bulk_import_delete, name='bulk_import_delete'),

    # --- BİLDİRİM MERKEZİ ---
    path('notifications/', views.notification_list, name='notification_list'),
    path('notification/<int:pk>/click/', views.notification_click_redirect, name='notification_click'),
    path('notification/<int:pk>/mark-read/', views.mark_notification_read_ajax, name='notification_mark_read'),
    path('notification/mark-all-read/', views.mark_all_notifications_read_ajax, name='notification_mark_all_read'),
    path('notifications/<int:pk>/delete/', views.notification_delete, name='notification_delete'),
    path('notifications/delete-all/', views.notification_delete_all, name='notification_delete_all'),

    # --- PROMPT YÖNETİMİ ---
    path('prompts/', views.prompt_list_view, name='prompt_list'),
    path('prompts/yeni/', views.prompt_create_view, name='prompt_create'),
    path('prompts/duzenle/<int:pk>/', views.prompt_edit_view, name='prompt_edit'),
    path('prompts/sil/<int:pk>/', views.prompt_delete_view, name='prompt_delete'),

# --- SİSTEM HATALARI VE GÖREV YÖNETİMİ ---
    path('system-errors/', views.system_errors_view, name='system_errors'),
    path('system-errors/resolve/<int:log_id>/', views.resolve_error_ajax, name='resolve_error_ajax'),
    path('system-errors/retry/<int:log_id>/', views.retry_task_ajax, name='retry_task_ajax'),
]