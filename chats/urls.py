# chats/urls.py
from django.urls import path
from . import views

app_name = 'chats'

urlpatterns = [
    path('export/<int:session_id>/', views.export_chat, name='export_chat'),
    # 1. ÖNCELİKLİ YOLLAR (Sabit URL'ler her zaman en üstte olmalı)
    # -------------------------------------------------------------------------
    path('new/', views.create_new_chat, name='create_new_chat'),
    path('send-ajax/<int:session_id>/', views.ajax_send_message, name='ajax_send_message'),
    path('delete/<int:session_id>/', views.delete_chat, name='delete_chat'),
    path('update-gem/<int:session_id>/<int:gem_id>/', views.update_gem, name='update_gem'),
    path('rename/<int:session_id>/', views.rename_chat, name='rename_chat'),
    
    # YENİ: SABİTLEME VE YILDIZLAMA (AJAX) - Bunlar artık yukarıda olduğu için çakışmayacak
    path('toggle-pin/<int:session_id>/', views.toggle_pin_chat, name='toggle_pin_chat'),
    path('toggle-star/<int:message_id>/', views.toggle_star_message, name='toggle_star_message'),
    # YENİ: Hafızaya Ekleme
    path('add-memory/<int:message_id>/', views.add_to_memory, name='add_to_memory'),

    # 2. ANA DİZİN
    # -------------------------------------------------------------------------
    path('', views.chat_room_view, name='chat_room'),
    
    # 3. DİNAMİK YOLLAR (En geniş kapsamlı kural en altta olmalı)
    # -------------------------------------------------------------------------
    # Bu kural en altta olduğu için, yukarıdaki 'new', 'toggle-pin' gibi 
    # özel kelimeleri artık "yutmayacak".
    path('<str:username>/<int:session_number>/', views.chat_room_view, name='chat_room_with_id'),


    path('starred/', views.starred_messages_view, name='starred_messages'),
    
]