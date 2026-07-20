from django.contrib import admin
from .models import Purchase, PurchaseDetail


class PurchaseDetailInline(admin.TabularInline):
    model = PurchaseDetail
    fields = ['product', 'quantity', 'unit_cost', 'subtotal']
    readonly_fields = ['subtotal']
    extra = 3


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ['id', 'supplier', 'document_number', 'purchase_date', 'total']
    list_filter = ['supplier', 'purchase_date']
    search_fields = ['document_number', 'supplier__name']
    inlines = [PurchaseDetailInline]
