from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .forms import EmailTestForm


@login_required
def test_email(request):
    """Vista para probar el envío de correos"""
    
    if not request.user.is_superuser:
        messages.error(request, 'No tienes permiso para esta acción.')
        return redirect('billing:home')
    
    if request.method == 'POST':
        form = EmailTestForm(request.POST)
        if form.is_valid():
            # ⚠️ CORREO DESTINATARIO - EL QUE ESCRIBES EN EL FORMULARIO
            email_destino = form.cleaned_data['email']
            mensaje = form.cleaned_data.get('mensaje', 'Correo de prueba desde Minimarket Murciélago S.A.')
            
            context = {
                'mensaje': mensaje,
                'usuario': request.user,
            }
            
            html_message = render_to_string('notifications/email_welcome.html', context)
            plain_message = strip_tags(html_message)
            
            try:
                # ⚠️ ENVIAR AL CORREO QUE INGRESASTE
                email = EmailMultiAlternatives(
                    subject='Prueba de correo - Minimarket Murciélago S.A.',
                    body=plain_message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    to=[email_destino],  # ← AQUÍ VA EL CORREO QUE INGRESASTE
                )
                email.attach_alternative(html_message, "text/html")
                email.send(fail_silently=False)
                
                messages.success(request, f'✅ Correo enviado exitosamente a {email_destino}')
                
            except Exception as e:
                messages.error(request, f'❌ Error al enviar correo: {str(e)}')
            
            return redirect('notifications:test_email')
    else:
        form = EmailTestForm()
    
    context = {
        'form': form,
        'title': 'Prueba de Correo',
        'email_backend': settings.EMAIL_BACKEND,
        'email_host': getattr(settings, 'EMAIL_HOST', 'No configurado'),
        'email_port': getattr(settings, 'EMAIL_PORT', 'No configurado'),
        'default_from': settings.DEFAULT_FROM_EMAIL,
    }
    
    return render(request, 'notifications/test_email.html', context)