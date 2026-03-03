from django.urls import path

from .views import admin_dashboard

app_name = 'files'

urlpatterns = [
    path('admin/dashboard/', admin_dashboard, name='admin_dashboard'),
]
