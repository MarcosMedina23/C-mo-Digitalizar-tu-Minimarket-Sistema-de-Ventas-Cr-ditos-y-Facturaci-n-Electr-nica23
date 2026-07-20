from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from billing.models import Invoice
from .forms import ElectronicInvoiceForm
from .xml_generator import generar_xml_factura
from .signature import firmar_xml
import os


@login_required
def facturas_disponibles(request):
    """Lista de facturas disponibles para facturación electrónica"""
    
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para acceder a esta sección.')
            return redirect('billing:home')
    
    facturas = Invoice.objects.select_related('customer').prefetch_related('details__product').filter(
        is_active=True
    ).order_by('-invoice_date')
    
    return render(request, 'electronic_invoice/facturas_disponibles.html', {
        'facturas': facturas,
        'title': 'Facturas para Facturación Electrónica'
    })


@login_required
def generar_factura_electronica(request, invoice_id):
    """Generar factura electrónica para una factura"""
    
    invoice = get_object_or_404(
        Invoice.objects.prefetch_related('details__product', 'customer'),
        pk=invoice_id
    )
    
    if not request.user.is_superuser:
        user_groups = list(request.user.groups.values_list('name', flat=True))
        if 'Administrador' not in user_groups:
            messages.error(request, 'No tienes permiso para generar facturas electrónicas.')
            return redirect('billing:home')
    
    if request.method == 'POST':
        form = ElectronicInvoiceForm(request.POST)
        if form.is_valid():
            # ✅ GENERAR XML
            xml_content = generar_xml_factura(invoice)
            
            # ✅ FIRMAR XML
            if form.cleaned_data.get('firmar', True):
                try:
                    xml_content = firmar_xml(xml_content)
                except Exception as e:
                    messages.error(request, f'Error al firmar el XML: {str(e)}')
                    return redirect('billing:invoice_detail', pk=invoice.id)
            
            # ✅ GUARDAR XML EN SESIÓN
            request.session['xml_content'] = xml_content
            
            # ✅ ENVIAR EMAIL
            enviar_email = form.cleaned_data.get('enviar_email', True)
            
            print(f"\n{'='*60}")
            print(f"📧 FACTURA ELECTRÓNICA #{invoice.id}")
            print(f"   Enviar email: {enviar_email}")
            print(f"   Email cliente: {invoice.customer.email}")
            print(f"   Total: ${invoice.total}")
            print(f"{'='*60}\n")
            
            if enviar_email and invoice.customer.email:
                try:
                    # ✅ OBTENER DETALLES
                    detalles = list(invoice.details.all().select_related('product'))
                    
                    print(f"   Productos encontrados: {len(detalles)}")
                    for d in detalles:
                        print(f"     - {d.product.name} x{d.quantity} = ${d.subtotal}")
                    
                    # ✅ CONTEXTO PARA EL CORREO
                    context = {
                        'invoice': invoice,
                        'customer': invoice.customer,
                        'subtotal': invoice.subtotal,
                        'tax': invoice.tax,
                        'total': invoice.total,
                        'tipo_pago': invoice.get_tipo_pago_display() if hasattr(invoice, 'get_tipo_pago_display') else 'Contado',
                        'estado': invoice.get_estado_display() if hasattr(invoice, 'get_estado_display') else 'PENDIENTE',
                        'detalles': detalles,
                        'total_items': sum(d.quantity for d in detalles),
                        'fecha': invoice.invoice_date.strftime('%d/%m/%Y %H:%M'),
                        'empresa': 'Minimarket Murciélago S.A.',
                        'ruc': '1234567890001',
                        'direccion': 'Av. Principal #123, Quito - Ecuador',
                        'telefono': '(02) 1234-5678',
                    }
                    
                    # ✅ RENDERIZAR HTML
                    html_message = render_to_string('electronic_invoice/send_email.html', context)
                    
                    # ✅ TEXTO PLANO
                    plain_message = f"""
============================================
FACTURA ELECTRÓNICA #{invoice.id}
============================================

Empresa: Minimarket Murciélago S.A.
RUC: 1234567890001
Fecha: {invoice.invoice_date.strftime('%d/%m/%Y %H:%M')}

--------------------------------------------
DATOS DEL CLIENTE
--------------------------------------------
Nombre: {invoice.customer.full_name}
CI/RUC: {invoice.customer.dni}
Email: {invoice.customer.email}

--------------------------------------------
DETALLE DE PRODUCTOS
--------------------------------------------
"""
                    if detalles:
                        for d in detalles:
                            plain_message += f"{d.quantity}x {d.product.name} - ${d.subtotal}\n"
                    else:
                        plain_message += "⚠️ No hay productos en esta factura.\n"
                    
                    plain_message += f"""
--------------------------------------------
RESUMEN
--------------------------------------------
Subtotal: ${invoice.subtotal}
IVA (15%): ${invoice.tax}
TOTAL: ${invoice.total}

--------------------------------------------
Información de Pago
--------------------------------------------
Tipo de Pago: {invoice.get_tipo_pago_display()}
Estado: {invoice.get_estado_display()}

============================================
Minimarket Murciélago S.A.
Av. Principal #123, Quito - Ecuador
(02) 1234-5678
============================================
"""
                    
                    # ✅ CREAR EMAIL
                    email = EmailMultiAlternatives(
                        subject=f'✅ Factura Electrónica #{invoice.id} - Minimarket Murciélago S.A.',
                        body=plain_message,
                        from_email=settings.DEFAULT_FROM_EMAIL,
                        to=[invoice.customer.email],
                    )
                    email.attach_alternative(html_message, "text/html")
                    email.attach(f'factura_{invoice.id}.xml', xml_content, 'application/xml')
                    
                    # ✅ ENVIAR EMAIL
                    email.send(fail_silently=False)
                    
                    print(f"\n✅ Correo enviado a {invoice.customer.email}")
                    messages.success(request, f'✅ Factura electrónica enviada a {invoice.customer.email}')
                    
                except Exception as e:
                    print(f"\n❌ Error al enviar email: {str(e)}")
                    messages.warning(request, f'⚠️ No se pudo enviar el email: {str(e)}')
            else:
                if not invoice.customer.email:
                    print("   ⚠️ Cliente sin email - no se envía correo")
                    messages.warning(request, '⚠️ El cliente no tiene email registrado.')
            
            messages.success(request, '✅ XML generado exitosamente.')
            return redirect('billing:invoice_detail', pk=invoice.id)
        else:
            messages.error(request, '❌ Formulario inválido')
    else:
        form = ElectronicInvoiceForm(initial={'invoice_id': invoice.id})
    
    context = {
        'form': form,
        'invoice': invoice,
        'title': 'Generar Factura Electrónica',
        'sri_ambiente': settings.SRI_AMBIENTE,
        'sri_tipo_emision': settings.SRI_TIPO_EMISION,
        'sri_certificado': os.path.basename(settings.SRI_CERTIFICADO_PATH) if settings.SRI_CERTIFICADO_PATH else 'No configurado',
    }
    
    return render(request, 'electronic_invoice/invoice_xml.html', context)


@login_required
def descargar_xml(request, invoice_id):
    """Descargar el XML de la factura electrónica"""
    
    xml_content = request.session.get('xml_content')
    
    if not xml_content:
        messages.error(request, 'No hay XML generado para esta factura.')
        return redirect('billing:invoice_detail', pk=invoice_id)
    
    response = HttpResponse(xml_content, content_type='application/xml')
    response['Content-Disposition'] = f'attachment; filename="factura_{invoice_id}.xml"'
    
    return response


@login_required
def preview_xml(request, invoice_id):
    """Vista previa del XML de la factura electrónica"""
    
    invoice = get_object_or_404(Invoice, pk=invoice_id)
    xml_content = generar_xml_factura(invoice)
    
    return render(request, 'electronic_invoice/xml_preview.html', {
        'invoice': invoice,
        'xml_content': xml_content,
    })