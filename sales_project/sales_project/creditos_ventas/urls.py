from django.urls import path
from . import views

app_name = 'creditos_ventas'

urlpatterns = [
    path('', views.invoice_list, name='invoice_list'),
    path('create/', views.invoice_credito_create, name='invoice_create'),
    path('<int:pk>/', views.invoice_detail, name='invoice_detail'),
    path('cuotas/<int:factura_id>/', views.cuotas_list, name='cuotas_list'),
    path('pago-cuota/<int:cuota_id>/', views.registrar_pago_cuota, name='registrar_pago'),
]