# bookcase/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import UserFile
from django.views.decorators.http import require_POST

@login_required
def library_view(request):
    files = UserFile.objects.filter(user=request.user)
    
    # Kullanıcının sahip olduğu benzersiz dosya uzantılarını sekmeler için alıyoruz
    extensions = files.values_list('extension', flat=True).distinct()
    
    if request.method == 'POST':
        uploaded_files = request.FILES.getlist('files')
        if uploaded_files:
            for f in uploaded_files:
                UserFile.objects.create(user=request.user, file=f)
            messages.success(request, f"{len(uploaded_files)} dosya kitaplığa eklendi.")
            return redirect('bookcase:library')

    return render(request, 'bookcase/library.html', {
        'files': files,
        'extensions': extensions
    })

@login_required
@require_POST
def file_delete(request, file_id):
    file_obj = UserFile.objects.filter(id=file_id, user=request.user).first()
    if file_obj:
        file_obj.delete()      # Veritabanı kaydını siler
        messages.success(request, "Dosya başarıyla silindi.")
    return redirect('bookcase:library')
