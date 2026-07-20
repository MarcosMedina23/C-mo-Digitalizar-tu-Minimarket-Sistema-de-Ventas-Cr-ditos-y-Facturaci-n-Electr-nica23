from django.db import models
from django.core.exceptions import ValidationError
from django.utils import timezone
from billing.models import Invoice
from decimal import Decimal


class CuotaVenta(models.Model):
    """Cuotas generadas para facturas a crédito"""
    
    ESTADO_CHOICES = [
        ('PENDIENTE', 'Pendiente'),
        ('PAGADA', 'Pagada'),
    ]
    
    factura = models.ForeignKey(
        Invoice, 
        on_delete=models.PROTECT, 
        related_name="cuotas"
    )
    numero = models.PositiveIntegerField(verbose_name='Número de Cuota')
    fecha_vencimiento = models.DateField(verbose_name='Fecha de Vencimiento')
    valor = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        verbose_name='Valor de la Cuota'
    )
    saldo = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        verbose_name='Saldo Pendiente'
    )
    estado = models.CharField(
        max_length=15,
        choices=ESTADO_CHOICES,
        default='PENDIENTE',
        verbose_name='Estado'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'Cuota de Venta'
        verbose_name_plural = 'Cuotas de Ventas'
        ordering = ['factura', 'numero']
        unique_together = ['factura', 'numero']
    
    def __str__(self):
        return f'Cuota #{self.numero} - Factura #{self.factura.id} - ${self.saldo}'
    
    def clean(self):
        if self.valor < 0:
            raise ValidationError('El valor de la cuota no puede ser negativo.')
        if self.saldo < 0:
            raise ValidationError('El saldo no puede ser negativo.')
    
    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
    
    def esta_pagada(self):
        return self.saldo == 0
    
    def registrar_pago(self, monto, fecha=None, observacion=''):
        if monto is None:
            raise ValidationError('El monto del pago es requerido.')
        if monto <= 0:
            raise ValidationError('El monto del pago debe ser mayor a 0.')
        if monto > self.saldo:
            raise ValidationError(
                f'El monto ({monto}) excede el saldo disponible ({self.saldo}).'
            )
        
        if fecha is None:
            fecha = timezone.now().date()
        
        PagoCuotaVenta.objects.create(
            cuota=self,
            fecha=fecha,
            valor=monto,
            observacion=observacion
        )
        
        self.saldo -= monto
        if self.saldo == 0:
            self.estado = 'PAGADA'
        self.save()
        
        self.factura.actualizar_estado()
        
        return True


class PagoCuotaVenta(models.Model):
    """Historial de pagos realizados a cuotas de venta"""
    
    cuota = models.ForeignKey(
        CuotaVenta, 
        on_delete=models.PROTECT, 
        related_name="pagos"
    )
    fecha = models.DateField(verbose_name='Fecha de Pago')
    valor = models.DecimalField(
        max_digits=10, 
        decimal_places=2,
        verbose_name='Valor Pagado'
    )
    observacion = models.TextField(
        blank=True, 
        verbose_name='Observación'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name = 'Pago de Cuota de Venta'
        verbose_name_plural = 'Pagos de Cuotas de Ventas'
        ordering = ['-fecha']
    
    def __str__(self):
        return f'Pago ${self.valor} - Cuota #{self.cuota.numero}'
    
    def clean(self):
        # ⚠️ CORREGIDO: Validar que valor no sea None
        if self.valor is None:
            raise ValidationError('El valor del pago es requerido.')
        if self.valor <= 0:
            raise ValidationError('El valor del pago debe ser mayor a 0.')