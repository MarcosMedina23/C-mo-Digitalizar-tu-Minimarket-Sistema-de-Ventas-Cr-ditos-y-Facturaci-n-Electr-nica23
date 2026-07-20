from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth.models import User
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from django.conf import settings
from billing.models import Invoice


@receiver(post_save, sender=User)
def send_welcome_email(sender, instance, created, **kwargs):
    """Enviar correo de bienvenida cuando se crea un nuevo usuario"""
    if created and instance.email:
        subject = '¡Bienvenido a Minimarket Murciélago S.A.!'
        
        context = {
            'user': instance,
            'nombre': instance.first_name or instance.username,
        }
        
        html_message = render_to_string('notifications/email_welcome.html', context)
        plain_message = strip_tags(html_message)
        
        try:
            email = EmailMultiAlternatives(
                subject=subject,
                body=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[instance.email],
            )
            email.attach_alternative(html_message, "text/html")
            email.send(fail_silently=False)
            print(f'✅ Correo de bienvenida enviado a {instance.email}')
        except Exception as e:
            print(f'❌ Error al enviar correo de bienvenida: {e}')


@receiver(post_save, sender=Invoice)
def send_invoice_email(sender, instance, created, **kwargs):
    """Enviar correo con la factura cuando se crea una nueva factura"""
    if created and instance.customer and instance.customer.email:
        
        # ✅ OBTENER DETALLES CON PRODUCTOS
        detalles = instance.details.all().select_related('product')
        
        print(f"\n{'='*60}")
        print(f"📧 SEÑAL: Enviando correo para factura #{instance.id}")
        print(f"   Cliente: {instance.customer.email}")
        print(f"   Total: ${instance.total}")
        print(f"   Productos: {detalles.count()}")
        for d in detalles:
            print(f"     - {d.product.name} x{d.quantity} = ${d.subtotal}")
        print(f"{'='*60}\n")
        
        subject = f'✅ Factura #{instance.id} - Minimarket Murciélago S.A.'
        
        context = {
            'invoice': instance,
            'customer': instance.customer,
            'subtotal': instance.subtotal,
            'tax': instance.tax,
            'total': instance.total,
            'tipo_pago': instance.get_tipo_pago_display() if hasattr(instance, 'get_tipo_pago_display') else 'Contado',
            'estado': instance.get_estado_display() if hasattr(instance, 'get_estado_display') else 'PENDIENTE',
            'detalles': detalles,  # ✅ IMPORTANTE
            'total_items': sum(d.quantity for d in detalles),
            'fecha': instance.invoice_date.strftime('%d/%m/%Y %H:%M'),
            'empresa': 'Minimarket Murciélago S.A.',
            'ruc': '1234567890001',
            'direccion': 'Av. Principal #123, Quito - Ecuador',
            'telefono': '(02) 1234-5678',
        }
        
        html_message = render_to_string('notifications/email_invoice.html', context)
        plain_message = strip_tags(html_message)
        
        try:
            email = EmailMultiAlternatives(
                subject=subject,
                body=plain_message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[instance.customer.email],
            )
            email.attach_alternative(html_message, "text/html")
            email.send(fail_silently=False)
            print(f'✅ Correo de factura #{instance.id} enviado a {instance.customer.email}')
        except Exception as e:
            print(f'❌ Error al enviar correo de factura: {e}')