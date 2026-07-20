from django.test import TestCase
from django.contrib.auth.models import User
from django.core import mail
from django.template.loader import render_to_string
from billing.models import Customer, Invoice


class NotificationsTestCase(TestCase):
    """Pruebas para el módulo de notificaciones"""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
            email='test@test.com',
            first_name='Test'
        )

        self.customer = Customer.objects.create(
            dni='1234567890',
            first_name='Juan',
            last_name='Perez',
            email='juan@test.com'
        )

        self.invoice = Invoice.objects.create(
            customer=self.customer,
            subtotal=100.00,
            tax=15.00,
            total=115.00
        )

    def test_welcome_email(self):
        """Probar envío de correo de bienvenida"""
        # Crear nuevo usuario para activar señal
        new_user = User.objects.create_user(
            username='newuser',
            password='testpass123',
            email='new@test.com'
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, '¡Bienvenido a Minimarket Murciélago S.A.!')
        self.assertEqual(mail.outbox[0].recipients()[0], 'new@test.com')

    def test_invoice_email(self):
        """Probar envío de correo de factura"""
        # Crear nueva factura para activar señal
        new_invoice = Invoice.objects.create(
            customer=self.customer,
            subtotal=100.00,
            tax=15.00,
            total=115.00
        )

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].subject, f'Factura #{new_invoice.id} - Minimarket Murciélago S.A.')
        self.assertEqual(mail.outbox[0].recipients()[0], 'juan@test.com')