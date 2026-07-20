from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.utils import timezone
from django.db import transaction, models
from decimal import Decimal, ROUND_HALF_UP
from datetime import timedelta
import json

from purchasing.models import Purchase, PurchaseDetail
from billing.models import Supplier, Product
from shared.decorators import audit_action
from .models import CuotaCompra, PagoCuotaCompra
from .forms import PurchaseCreditoForm, PagoCuotaCompraForm


@login_required
@audit_action('CREATE_PURCHASE_CREDITO')
def purchase_credito_create(request):
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Analista de Compras' not in user_groups and 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para crear compras.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = PurchaseCreditoForm(request.POST)
        
        product_ids = request.POST.getlist('product_ids[]')
        quantities = request.POST.getlist('quantities[]')
        costs = request.POST.getlist('costs[]')
        
        # ⚠️ VERIFICAR QUE HAY PRODUCTOS
        if not product_ids or not any(product_ids):
            messages.error(request, 'Debe agregar al menos un producto.')
            suppliers = Supplier.objects.filter(is_active=True)
            products = Product.objects.filter(is_active=True)
            return render(request, 'creditos_compras/purchase_form.html', {
                'form': form,
                'suppliers': suppliers,
                'products': products,
                'title': 'Nueva Compra'
            })
        
        if form.is_valid():
            with transaction.atomic():
                try:
                    purchase = form.save(commit=False)
                    purchase.tipo_pago = form.cleaned_data['tipo_pago']
                    
                    if purchase.tipo_pago == 'CONTADO':
                        purchase.estado = 'PAGADA'
                        purchase.saldo = 0
                    else:
                        purchase.estado = 'PENDIENTE'
                        purchase.saldo = 0
                    
                    purchase.save()
                    
                    subtotal = Decimal('0.00')
                    for i, product_id in enumerate(product_ids):
                        if product_id:
                            try:
                                product = Product.objects.get(pk=int(product_id))
                                quantity = int(quantities[i]) if i < len(quantities) and quantities[i] else 1
                                cost_value = costs[i] if i < len(costs) and costs[i] else str(product.unit_price)
                                unit_cost = Decimal(cost_value)
                                
                                PurchaseDetail.objects.create(
                                    purchase=purchase,
                                    product=product,
                                    quantity=quantity,
                                    unit_cost=unit_cost,
                                    subtotal=quantity * unit_cost
                                )
                                subtotal += quantity * unit_cost
                            except Product.DoesNotExist:
                                messages.error(request, f'Producto no encontrado: {product_id}')
                                continue
                    
                    purchase.subtotal = subtotal
                    purchase.tax = subtotal * Decimal('0.15')
                    purchase.total = purchase.subtotal + purchase.tax
                    
                    if purchase.tipo_pago == 'CREDITO':
                        numero_cuotas = form.cleaned_data.get('numero_cuotas', 1)
                        if numero_cuotas and numero_cuotas > 0:
                            generar_cuotas_compra(purchase, numero_cuotas)
                    
                    purchase.save()
                    
                    for detail in purchase.details.all():
                        Product.objects.filter(pk=detail.product.pk).update(
                            stock=models.F('stock') + detail.quantity
                        )
                    
                    messages.success(
                        request, 
                        f'✅ Compra #{purchase.id} registrada. Total: ${purchase.total}'
                    )
                    
                    if purchase.tipo_pago == 'CREDITO':
                        messages.info(
                            request, 
                            f'✅ Se generaron {numero_cuotas} cuotas para el pago.'
                        )
                    
                    return redirect('creditos_compras:purchase_detail', pk=purchase.id)
                    
                except Exception as e:
                    messages.error(request, f'Error al guardar: {str(e)}')
                    return redirect('creditos_compras:purchase_create')
        else:
            # ⚠️ MOSTRAR ERRORES DEL FORMULARIO
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f'{field}: {error}')
    else:
        form = PurchaseCreditoForm()
    
    suppliers = Supplier.objects.filter(is_active=True)
    products = Product.objects.filter(is_active=True)
    
    return render(request, 'creditos_compras/purchase_form.html', {
        'form': form,
        'suppliers': suppliers,
        'products': products,
        'title': 'Nueva Compra'
    })


def generar_cuotas_compra(purchase, numero_cuotas):
    if numero_cuotas < 1:
        raise ValueError('El número de cuotas debe ser mayor a 0.')
    
    valor_total = purchase.total
    
    if valor_total <= 0:
        valor_total = Decimal('0.01')
    
    valor_cuota = valor_total / numero_cuotas
    valor_cuota = valor_cuota.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    
    fecha_inicio = timezone.now().date()
    
    cuotas_creadas = []
    for i in range(numero_cuotas):
        fecha_vencimiento = fecha_inicio + timedelta(days=30 * (i + 1))
        
        if i == numero_cuotas - 1:
            suma_anterior = sum(c.valor for c in cuotas_creadas)
            valor = valor_total - suma_anterior
            valor = valor.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        else:
            valor = valor_cuota
        
        if valor < 0:
            valor = Decimal('0.00')
        
        cuota = CuotaCompra.objects.create(
            compra=purchase,
            numero=i + 1,
            fecha_vencimiento=fecha_vencimiento,
            valor=valor,
            saldo=valor,
            estado='PENDIENTE'
        )
        cuotas_creadas.append(cuota)
    
    total_cuotas = sum(c.valor for c in cuotas_creadas)
    purchase.saldo = total_cuotas
    purchase.save()
    
    return cuotas_creadas


@login_required
def purchase_detail(request, pk):
    purchase = get_object_or_404(
        Purchase.objects.prefetch_related('details__product', 'cuotas'),
        pk=pk
    )
    return render(request, 'creditos_compras/purchase_detail.html', {'purchase': purchase})


@login_required
def purchase_list(request):
    purchases = Purchase.objects.select_related('supplier').all()
    tipo_pago = request.GET.get('tipo_pago', '')
    if tipo_pago:
        purchases = purchases.filter(tipo_pago=tipo_pago)
    estado = request.GET.get('estado', '')
    if estado:
        purchases = purchases.filter(estado=estado)
    return render(request, 'creditos_compras/purchase_list.html', {
        'purchases': purchases,
        'tipo_pago': tipo_pago,
        'estado': estado
    })


@login_required
def registrar_pago_cuota_compra(request, cuota_id):
    cuota = get_object_or_404(CuotaCompra, pk=cuota_id)
    if cuota.estado == 'PAGADA':
        messages.error(request, 'Esta cuota ya está pagada.')
        return redirect('creditos_compras:cuotas_list', compra_id=cuota.compra.id)
    
    if request.method == 'POST':
        form = PagoCuotaCompraForm(request.POST, cuota=cuota)
        if form.is_valid():
            try:
                cuota.registrar_pago(
                    monto=form.cleaned_data['valor'],
                    fecha=form.cleaned_data['fecha'],
                    observacion=form.cleaned_data['observacion']
                )
                messages.success(request, f'✅ Pago de ${form.cleaned_data["valor"]} registrado correctamente.')
                if cuota.esta_pagada():
                    messages.info(request, '¡La cuota ha sido pagada completamente!')
                return redirect('creditos_compras:cuotas_list', compra_id=cuota.compra.id)
            except ValidationError as e:
                messages.error(request, str(e))
    else:
        form = PagoCuotaCompraForm(cuota=cuota)
    return render(request, 'creditos_compras/pago_form.html', {'cuota': cuota, 'form': form})


@login_required
def cuotas_list_compra(request, compra_id):
    compra = get_object_or_404(Purchase, pk=compra_id)
    cuotas = compra.cuotas.all()
    return render(request, 'creditos_compras/cuotas_list.html', {'compra': compra, 'cuotas': cuotas})