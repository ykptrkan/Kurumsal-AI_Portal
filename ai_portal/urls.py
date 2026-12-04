# ai_portal/urls.py
# from django.contrib import admin # Klasik admin importunu sildik/etkisizleştirdik
from django.urls import path, include, re_path
from django.conf import settings
from .media import protected_media
from django.shortcuts import redirect, render
from django.views.static import serve

urlpatterns = [
    # Ana dizin: Giriş yapmışsa 'chat_room'a, yapmamışsa 'login'e yönlendirir
    path('', lambda request: redirect('chats:chat_room') if request.user.is_authenticated else redirect('accounts:login')),

    path('admin/', include('backoffice.urls')),
    
    # Accounts uygulamasını kök dizine bağla (Böylece direkt /login/, /profile/ olur)
    path('', include('accounts.urls', namespace='accounts')), 
    
    # Chats uygulamasını /chat/ altına bağla
    path('chat/', include('chats.urls', namespace='chats')),

    path('support/', include('support.urls')),

    path('kitaplik/', include('bookcase.urls')),
]

# Geliştirme ortamında (DEBUG=True) medya dosyalarını sunmak ve hata sayfalarını test etmek için
if settings.DEBUG:
    # Özel hata sayfalarının tasarımlarını test edebilmen için geçici URL'ler
    urlpatterns += [
        path('test-404/', lambda request: render(request, 'errors/404.html', status=404)),
        path('test-403/', lambda request: render(request, 'errors/403.html', status=403)),
        path('test-500/', lambda request: render(request, 'errors/500.html', status=500)),
    ]


# YENİ: DEBUG=False olsa bile Medya (ve Statik) dosyalarını Django üzerinden sunmaya zorluyoruz
urlpatterns += [
    re_path(r'^media/(?P<path>.*)$', protected_media),
    re_path(r'^static/(?P<path>.*)$', serve, {'document_root': settings.STATICFILES_DIRS[0]}),
]


# Django'nun varsayılan hata yakalayıcılarını (handlers) bizim fonksiyonlarımızla eziyoruz (override)
# Bu satırlar DEBUG=False olduğunda otomatik olarak devreye girer.
handler404 = 'chats.views.custom_404_view'
handler403 = 'chats.views.custom_403_view'
handler500 = 'chats.views.custom_500_view'