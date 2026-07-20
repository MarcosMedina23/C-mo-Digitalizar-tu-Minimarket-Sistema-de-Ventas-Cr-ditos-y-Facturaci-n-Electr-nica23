from django.urls import path
from . import views

app_name = 'creditos_compras'

urlpatterns = [
    path('', views.purchase_list, name='purchase_list'),
    path('create/', views.purchase_credito_create, name='purchase_create'),
    path('<int:pk>/', views.purchase_detail, name='purchase_detail'),
    path('cuotas/<int:compra_id>/', views.cuotas_list_compra, name='cuotas_list'),
    path('pago-cuota/<int:cuota_id>/', views.registrar_pago_cuota_compra, name='registrar_pago'),
]