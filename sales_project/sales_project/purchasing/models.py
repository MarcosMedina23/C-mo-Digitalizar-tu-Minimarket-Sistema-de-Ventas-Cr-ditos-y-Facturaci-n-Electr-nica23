from django.db import models
from decimal import Decimal
from billing.models import Supplier, Product


class Purchase(models.Model):
    """Cabecera de compra. Documenta una adquisición a un proveedor."""
    
    # 🆕 NUEVOS CAMPOS PARA CRÉDITO
    TIPO_PAGO_CHOICES = [
        ('CONTADO', 'Contado'),
        ('CREDITO', 'Crédito'),
    ]
    
    ESTADO_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('PAGADA', 'Pagada'),
    ]
    
    supplier = models.ForeignKey(
        Supplier, on_delete=models.PROTECT, related_name='purchases'
    )
    document_number = models.CharField(
        max_length=20, verbose_name='N° Factura Proveedor'
    )
    purchase_date = models.DateTimeField(auto_now_add=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)
    
    # 🆕 NUEVOS CAMPOS
    tipo_pago = models.CharField(
        max_length=10,
        choices=TIPO_PAGO_CHOICES,
        default='CONTADO',
        verbose_name='Tipo de Pago'
    )
    saldo = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=0,
        verbose_name='Saldo Pendiente'
    )
    estado = models.CharField(
        max_length=15,
        choices=ESTADO_CHOICES,
        default='PENDIENTE',
        verbose_name='Estado'
    )

    class Meta:
        verbose_name = 'Purchase'
        verbose_name_plural = 'Purchases'
        ordering = ['-purchase_date']
        constraints = [
            models.UniqueConstraint(
                fields=['supplier', 'document_number'],
                name='unique_supplier_document'
            )
        ]

    def __str__(self):
        return f'Purchase #{self.id} - {self.supplier}'
    
    def esta_pagada(self):
        return self.estado == 'PAGADA'
    
    def actualizar_estado(self):
        """Actualiza el estado de la compra basado en las cuotas"""
        if self.tipo_pago == 'CONTADO':
            self.estado = 'PAGADA'
            self.saldo = 0
        else:
            # Verificar si todas las cuotas están pagadas
            cuotas_pendientes = self.cuotas.filter(estado='PENDIENTE')
            if not cuotas_pendientes.exists():
                self.estado = 'PAGADA'
                self.saldo = 0
            else:
                self.estado = 'PENDIENTE'
                total_saldo = sum(c.saldo for c in self.cuotas.all())
                self.saldo = total_saldo
        self.save()


class PurchaseDetail(models.Model):
    """Líneas de compra. Cada fila es un producto adquirido."""
    purchase = models.ForeignKey(
        Purchase, on_delete=models.CASCADE, related_name='details'
    )
    product = models.ForeignKey(
        Product, on_delete=models.PROTECT, related_name='purchase_details'
    )
    quantity = models.PositiveIntegerField(default=1)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self):
        return f'{self.product.name} x {self.quantity}'

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity * self.unit_cost
        super().save(*args, **kwargs)