# accounts/urls.py
from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    # Artık direkt http://127.0.0.1:8000/login/
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    # Artık direkt http://127.0.0.1:8000/profile/
    path('profile/', views.profile_view, name='profile'),
    
    # Dinamik Tema ve Font Güncelleme Endpoint'leri
    path('tema-degistir/', views.update_theme, name='update_theme'),
    path('font-degistir/', views.update_font, name='update_font'),

    # Cihaz Yönetimi URL'leri
    path('guvenlik/cihazlar/', views.active_sessions_view, name='active_sessions'),
    path('guvenlik/cihazlar/<int:session_id>/kapat/', views.terminate_device_session, name='terminate_session'),
]