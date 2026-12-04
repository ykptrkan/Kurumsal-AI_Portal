# accounts/views/auth_views.py
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme

def login_view(request):
    """
    Kullanıcının sisteme giriş yapmasını sağlar.
    ?next= parametresi varsa girişten sonra oraya, yoksa sohbete yönlendirir.
    """
    if request.user.is_authenticated:
        return redirect('chats:chat_room')

    if request.method == 'POST':
        kullanici_adi = request.POST.get('username')
        sifre = request.POST.get('password')
        next_url = request.GET.get('next', '')
        if not url_has_allowed_host_and_scheme(next_url, {request.get_host()}, require_https=request.is_secure()):
            next_url = 'chats:chat_room'

        user = authenticate(request, username=kullanici_adi, password=sifre)

        if user is not None:
            login(request, user)
            return redirect(next_url)
        else:
            messages.error(request, 'Kullanıcı adı veya şifre hatalı!')

    return render(request, 'accounts/login.html')

def logout_view(request):
    """
    Kullanıcı oturumunu sonlandırır ve giriş sayfasına yönlendirir.
    """
    logout(request)
    return redirect('accounts:login')