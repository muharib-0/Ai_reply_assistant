from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('generate-reply/<int:message_id>/', views.generate_reply, name='generate_reply'),
    path('generate_reply/', views.generate_reply, name='generate_reply'),
    path('fetch-emails/', views.fetch_emails, name='fetch_emails'),
    path('send-reply/', views.send_email_reply, name='send_email_reply'),
]
