from django.urls import path
from . import views

app_name = 'electronic_invoice'

urlpatterns = [
    path('', views.facturas_disponibles, name='lista'),
    path('generar/<int:invoice_id>/', views.generar_factura_electronica, name='generar'),
    path('descargar/<int:invoice_id>/', views.descargar_xml, name='descargar_xml'),
    path('preview/<int:invoice_id>/', views.preview_xml, name='preview_xml'),
]