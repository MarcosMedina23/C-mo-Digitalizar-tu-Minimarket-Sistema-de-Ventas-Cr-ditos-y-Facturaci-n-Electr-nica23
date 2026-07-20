from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('test-email/', views.test_email, name='test_email'),
]