from django.contrib import admin
from .models import CuotaCompra, PagoCuotaCompra


class PagoCuotaCompraInline(admin.TabularInline):
    model = PagoCuotaCompra
    extra = 1
    fields = ['fecha', 'valor', 'observacion']


@admin.register(CuotaCompra)
class CuotaCompraAdmin(admin.ModelAdmin):
    list_display = ['compra', 'numero', 'fecha_vencimiento', 'valor', 'saldo', 'estado']
    list_filter = ['estado', 'compra']
    search_fields = ['compra__id', 'compra__supplier__name']
    inlines = [PagoCuotaCompraInline]
    readonly_fields = ['created_at', 'updated_at']


@admin.register(PagoCuotaCompra)
class PagoCuotaCompraAdmin(admin.ModelAdmin):
    list_display = ['cuota', 'fecha', 'valor', 'observacion']
    list_filter = ['fecha']
    search_fields = ['cuota__compra__id']