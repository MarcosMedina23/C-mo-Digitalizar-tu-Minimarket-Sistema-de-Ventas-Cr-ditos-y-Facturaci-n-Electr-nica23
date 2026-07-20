from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import transaction, models
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
import json

from billing.models import Invoice, InvoiceDetail, Product, Customer
from shared.decorators import audit_action
from .models import CuotaVenta, PagoCuotaVenta
from .forms import InvoiceCreditoForm, PagoCuotaVentaForm


@login_required
@audit_action('CREATE_INVOICE_CREDITO')
def invoice_credito_create(request):
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Vendedor' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para crear facturas.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = InvoiceCreditoForm(request.POST)
        
        product_ids = request.POST.getlist('product_ids[]')
        quantities = request.POST.getlist('quantities[]')
        prices = request.POST.getlist('prices[]')
        
        if form.is_valid():
            with transaction.atomic():
                invoice = form.save(commit=False)
                invoice.tipo_pago = form.cleaned_data['tipo_pago']
                
                if invoice.tipo_pago == 'CONTADO':
                    invoice.estado = 'PAGADA'
                    invoice.saldo = 0
                else:
                    invoice.estado = 'PENDIENTE'
                    invoice.saldo = 0
                
                invoice.save()
                
                subtotal = Decimal('0.00')
                for i, product_id in enumerate(product_ids):
                    if product_id:
                        product = Product.objects.get(pk=int(product_id))
                        quantity = int(quantities[i]) if i < len(quantities) and quantities[i] else 1
                        # ⚠️ CORREGIDO: Si price está vacío, usar el precio del producto
                        price_value = prices[i] if i < len(prices) and prices[i] else str(product.unit_price)
                        unit_price = Decimal(price_value)
                        
                        detail = InvoiceDetail.objects.create(
                            invoice=invoice,
                            product=product,
                            quantity=quantity,
                            unit_price=unit_price,
                            subtotal=quantity * unit_price
                        )
                        subtotal += detail.subtotal
                
                invoice.subtotal = subtotal
                invoice.tax = subtotal * Decimal('0.15')
                invoice.total = invoice.subtotal + invoice.tax
                
                if invoice.tipo_pago == 'CREDITO':
                    numero_cuotas = form.cleaned_data['numero_cuotas']
                    generar_cuotas_venta(invoice, numero_cuotas)
                
                invoice.save()
                
                for detail in invoice.details.all():
                    Product.objects.filter(pk=detail.product.pk).update(
                        stock=models.F('stock') - detail.quantity
                    )
                
                messages.success(
                    request, 
                    f'Factura #{invoice.id} creada. Total: ${invoice.total}'
                )
                
                if invoice.tipo_pago == 'CREDITO':
                    messages.info(
                        request, 
                        f'Se generaron {numero_cuotas} cuotas para el pago.'
                    )
                
                return redirect('creditos_ventas:invoice_detail', pk=invoice.id)
    else:
        form = InvoiceCreditoForm()
    
    products = Product.objects.filter(is_active=True)
    customers = Customer.objects.filter(is_active=True)
    
    return render(request, 'creditos_ventas/invoice_form.html', {
        'form': form,
        'products': products,
        'customers': customers,
        'title': 'Nueva Factura'
    })


def generar_cuotas_venta(invoice, numero_cuotas):
    if numero_cuotas < 1:
        raise ValueError('El número de cuotas debe ser mayor a 0.')
    
    valor_total = invoice.total
    
    if valor_total <= 0:
        valor_total = Decimal('0.01')
    
    valor_cuota = valor_total / numero_cuotas
    
    # ⚠️ REDONDEAR A 2 DECIMALES
    valor_cuota = valor_cuota.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
    fecha_inicio = timezone.now().date()
    
    cuotas_creadas = []
    for i in range(numero_cuotas):
        fecha_vencimiento = fecha_inicio + timedelta(days=30 * (i + 1))
        
        if i == numero_cuotas - 1:
            # ⚠️ ÚLTIMA CUOTA: Restar el total de las cuotas anteriores
            suma_anterior = sum(c.valor for c in cuotas_creadas)
            valor = valor_total - suma_anterior
            # ⚠️ REDONDEAR A 2 DECIMALES
            valor = valor.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        else:
            valor = valor_cuota
        
        if valor < 0:
            valor = Decimal('0.00')
        
        # ⚠️ CREAR CUOTA CON VALOR REDONDEADO
        cuota = CuotaVenta.objects.create(
            factura=invoice,
            numero=i + 1,
            fecha_vencimiento=fecha_vencimiento,
            valor=valor,
            saldo=valor,
            estado='PENDIENTE'
        )
        cuotas_creadas.append(cuota)
    
    # ⚠️ ACTUALIZAR SALDO DE LA FACTURA CON EL TOTAL REDONDEADO
    total_cuotas = sum(c.valor for c in cuotas_creadas)
    invoice.saldo = total_cuotas
    invoice.save()
    
    return cuotas_creadas


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(
        Invoice.objects.prefetch_related('details__product', 'cuotas'),
        pk=pk
    )
    return render(request, 'creditos_ventas/invoice_detail.html', {'invoice': invoice})


@login_required
def invoice_list(request):
    invoices = Invoice.objects.select_related('customer').all()
    tipo_pago = request.GET.get('tipo_pago', '')
    if tipo_pago:
        invoices = invoices.filter(tipo_pago=tipo_pago)
    estado = request.GET.get('estado', '')
    if estado:
        invoices = invoices.filter(estado=estado)
    return render(request, 'creditos_ventas/invoice_list.html', {
        'invoices': invoices,
        'tipo_pago': tipo_pago,
        'estado': estado
    })


@login_required
def registrar_pago_cuota(request, cuota_id):
    cuota = get_object_or_404(CuotaVenta, pk=cuota_id)
    if cuota.estado == 'PAGADA':
        messages.error(request, 'Esta cuota ya está pagada.')
        return redirect('creditos_ventas:cuotas_list', factura_id=cuota.factura.id)
    
    if request.method == 'POST':
        form = PagoCuotaVentaForm(request.POST, cuota=cuota)
        if form.is_valid():
            try:
                cuota.registrar_pago(
                    monto=form.cleaned_data['valor'],
                    fecha=form.cleaned_data['fecha'],
                    observacion=form.cleaned_data['observacion']
                )
                messages.success(request, f'Pago de ${form.cleaned_data["valor"]} registrado correctamente.')
                if cuota.esta_pagada():
                    messages.info(request, '¡La cuota ha sido pagada completamente!')
                return redirect('creditos_ventas:cuotas_list', factura_id=cuota.factura.id)
            except ValidationError as e:
                messages.error(request, str(e))
    else:
        form = PagoCuotaVentaForm(cuota=cuota)
    return render(request, 'creditos_ventas/pago_form.html', {'cuota': cuota, 'form': form})


@login_required
def cuotas_list(request, factura_id):
    factura = get_object_or_404(Invoice, pk=factura_id)
    cuotas = factura.cuotas.all()
    return render(request, 'creditos_ventas/cuotas_list.html', {'factura': factura, 'cuotas': cuotas})