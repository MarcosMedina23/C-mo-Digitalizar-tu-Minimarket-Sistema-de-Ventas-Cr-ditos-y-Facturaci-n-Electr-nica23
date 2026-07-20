from django.contrib import admin
from .models import CuotaVenta, PagoCuotaVenta


class PagoCuotaVentaInline(admin.TabularInline):
    model = PagoCuotaVenta
    extra = 1
    fields = ['fecha', 'valor', 'observacion']


@admin.register(CuotaVenta)
class CuotaVentaAdmin(admin.ModelAdmin):
    list_display = ['factura', 'numero', 'fecha_vencimiento', 'valor', 'saldo', 'estado']
    list_filter = ['estado', 'factura']
    search_fields = ['factura__id', 'factura__customer__first_name']
    inlines = [PagoCuotaVentaInline]
    readonly_fields = ['created_at', 'updated_at']


@admin.register(PagoCuotaVenta)
class PagoCuotaVentaAdmin(admin.ModelAdmin):
    list_display = ['cuota', 'fecha', 'valor', 'observacion']
    list_filter = ['fecha']
    search_fields = ['cuota__factura__id']