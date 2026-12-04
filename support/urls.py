# support/urls.py
from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    path('create-ajax/', views.create_ticket_ajax, name='create_ticket_ajax'),
]