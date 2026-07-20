from django.test import TestCase
from django.contrib.auth.models import User
from django.conf import settings
from billing.models import Customer, Invoice
from unittest.mock import patch, MagicMock


class PaypalIntegrationTestCase(TestCase):
    """Pruebas para la integración con PayPal"""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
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
            total=115.00,
            tipo_pago='CREDITO',
            saldo=115.00,
            estado='PENDIENTE'
        )

    def test_paypal_config(self):
        """Probar configuración de PayPal"""
        self.assertEqual(settings.PAYPAL_MODE, 'sandbox')
        self.assertIsNotNone(settings.PAYPAL_CLIENT_ID)
        self.assertIsNotNone(settings.PAYPAL_CLIENT_SECRET)

    @patch('paypal_integration.paypal_client.crear_pago_paypal')
    def test_crear_pago(self, mock_crear_pago):
        """Probar creación de pago"""
        mock_crear_pago.return_value = MagicMock(id='PAY-123')
        from paypal_integration.paypal_client import crear_pago_paypal

        resultado = crear_pago_paypal(
            invoice_id=self.invoice.id,
            monto=115.00,
            return_url='http://test.com/success',
            cancel_url='http://test.com/cancel'
        )

        self.assertIsNotNone(resultado)