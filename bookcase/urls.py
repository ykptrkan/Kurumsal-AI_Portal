# bookcase/urls.py
from django.urls import path
from . import views

app_name = 'bookcase'

urlpatterns = [
    path('', views.library_view, name='library'),
    path('delete/<int:file_id>/', views.file_delete, name='file_delete'),
]