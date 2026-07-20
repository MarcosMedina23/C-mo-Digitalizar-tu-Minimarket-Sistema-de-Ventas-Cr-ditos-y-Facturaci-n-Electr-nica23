from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.urls import reverse
from billing.models import Invoice
from .forms import PayPalCheckoutForm
from .paypal_client import crear_pago_paypal, ejecutar_pago_paypal


@login_required
def checkout_paypal(request, invoice_id):
    """Iniciar el proceso de pago con PayPal"""
    
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    
    # Verificar que la factura esté pendiente
    if invoice.estado == 'PAGADA':
        messages.error(request, '❌ Esta factura ya está pagada.')
        return redirect('billing:invoice_detail', pk=invoice.id)
    
    # Verificar que sea una factura a crédito
    if invoice.tipo_pago != 'CREDITO':
        messages.error(request, '❌ Solo facturas a crédito pueden pagarse con PayPal.')
        return redirect('billing:invoice_detail', pk=invoice.id)
    
    # Obtener el saldo pendiente
    monto = float(invoice.saldo)
    
    if monto <= 0:
        messages.error(request, '❌ No hay saldo pendiente por pagar.')
        return redirect('billing:invoice_detail', pk=invoice.id)
    
    # ⚠️ VERIFICAR QUE HAY CREDENCIALES REALES
    if settings.PAYPAL_CLIENT_ID == 'tu_client_id' or settings.PAYPAL_CLIENT_ID == 'AbC123Xyz456...':
        messages.warning(request, '⚠️ PayPal no está configurado. Por favor, configura tus credenciales en settings.py')
        messages.info(request, '📌 Ve a https://developer.paypal.com/ para obtener tus credenciales.')
        return redirect('billing:invoice_detail', pk=invoice.id)
    
    # URLs de retorno
    return_url = request.build_absolute_uri(
        reverse('paypal_integration:payment_success')
    )
    cancel_url = request.build_absolute_uri(
        reverse('paypal_integration:payment_cancel')
    )
    
    # Crear el pago en PayPal
    payment = crear_pago_paypal(
        invoice_id=invoice.id,
        monto=monto,
        return_url=return_url,
        cancel_url=cancel_url
    )
    
    if payment:
        # Guardar el payment_id en la sesión
        request.session['paypal_payment_id'] = payment.id
        request.session['paypal_invoice_id'] = invoice.id
        
        # Redirigir a PayPal para aprobación
        for link in payment.links:
            if link.rel == "approval_url":
                return redirect(link.href)
    
    messages.error(request, '❌ Error al procesar el pago con PayPal.')
    return redirect('billing:invoice_detail', pk=invoice.id)


@login_required
def payment_success(request):
    """Callback de éxito después del pago en PayPal"""
    
    payment_id = request.GET.get('paymentId')
    payer_id = request.GET.get('PayerID')
    
    if not payment_id or not payer_id:
        messages.error(request, '❌ Faltan parámetros de pago.')
        return redirect('billing:home')
    
    # Verificar que coincida con la sesión
    session_payment_id = request.session.get('paypal_payment_id')
    invoice_id = request.session.get('paypal_invoice_id')
    
    if not session_payment_id or not invoice_id:
        messages.error(request, '❌ Sesión de pago inválida.')
        return redirect('billing:home')
    
    if payment_id != session_payment_id:
        messages.error(request, '❌ El pago no coincide con la sesión.')
        return redirect('billing:home')
    
    # Ejecutar el pago
    from .paypal_client import ejecutar_pago_paypal
    
    payment = ejecutar_pago_paypal(payment_id, payer_id)
    
    if payment:
        # Obtener la factura y registrar el pago
        invoice = get_object_or_404(Invoice, pk=invoice_id)
        
        # Registrar el pago en la primera cuota pendiente
        from creditos_ventas.models import CuotaVenta
        
        cuotas_pendientes = invoice.cuotas.filter(estado='PENDIENTE').order_by('numero')
        
        if cuotas_pendientes.exists():
            for cuota in cuotas_pendientes:
                if cuota.saldo > 0:
                    monto_pagado = float(payment.transactions[0].amount.total)
                    
                    if monto_pagado > float(cuota.saldo):
                        monto_pagado = float(cuota.saldo)
                    
                    cuota.registrar_pago(
                        monto=monto_pagado,
                        observacion=f'Pago con PayPal - ID: {payment.id}'
                    )
                    
                    messages.success(
                        request, 
                        f'✅ Pago de ${monto_pagado} registrado correctamente para la cuota #{cuota.numero}'
                    )
                    break
        
        # Limpiar sesión
        request.session.pop('paypal_payment_id', None)
        request.session.pop('paypal_invoice_id', None)
        
        return redirect('billing:invoice_detail', pk=invoice.id)
    
    messages.error(request, '❌ Error al ejecutar el pago en PayPal.')
    return redirect('billing:home')


@login_required
def payment_cancel(request):
    """Callback de cancelación del pago en PayPal"""
    
    messages.info(request, 'ℹ️ Has cancelado el pago con PayPal.')
    return redirect('billing:home')