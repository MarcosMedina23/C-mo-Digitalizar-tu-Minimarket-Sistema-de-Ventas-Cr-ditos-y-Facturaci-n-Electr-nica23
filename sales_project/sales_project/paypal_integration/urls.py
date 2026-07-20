from django.urls import path
from . import views

app_name = 'paypal_integration'

urlpatterns = [
    path('checkout/<int:invoice_id>/', views.checkout_paypal, name='checkout'),
    path('success/', views.payment_success, name='payment_success'),
    path('cancel/', views.payment_cancel, name='payment_cancel'),
]