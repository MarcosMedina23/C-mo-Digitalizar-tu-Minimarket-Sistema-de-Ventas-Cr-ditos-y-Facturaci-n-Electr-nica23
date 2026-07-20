from django.test import TestCase
from django.contrib.auth.models import User
from django.utils import timezone
from decimal import Decimal
from billing.models import Customer, Invoice, Product, Brand, ProductGroup
from creditos_ventas.models import CuotaVenta, PagoCuotaVenta


class CreditosVentasTestCase(TestCase):
    """Pruebas para el módulo de créditos de ventas"""

    def setUp(self):
        # Crear usuario
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123',
            email='test@test.com'
        )

        # Crear datos de prueba
        self.brand = Brand.objects.create(name='Test Brand')
        self.group = ProductGroup.objects.create(name='Test Group')
        self.product = Product.objects.create(
            name='Test Product',
            brand=self.brand,
            group=self.group,
            unit_price=10.00,
            stock=100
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

    def test_crear_cuotas(self):
        """Probar creación de cuotas"""
        from creditos_ventas.views import generar_cuotas_venta
        cuotas = generar_cuotas_venta(self.invoice, 3)

        self.assertEqual(cuotas.count(), 3)
        self.assertEqual(self.invoice.cuotas.count(), 3)
        self.assertEqual(self.invoice.saldo, 115.00)

    def test_registrar_pago_cuota(self):
        """Probar registro de pago de cuota"""
        from creditos_ventas.views import generar_cuotas_venta
        cuotas = generar_cuotas_venta(self.invoice, 3)

        cuota = cuotas.first()
        cuota.registrar_pago(50.00)

        self.assertEqual(cuota.saldo, cuota.valor - 50.00)
        self.assertEqual(PagoCuotaVenta.objects.count(), 1)

    def test_estado_factura(self):
        """Probar actualización de estado de factura"""
        from creditos_ventas.views import generar_cuotas_venta
        cuotas = generar_cuotas_venta(self.invoice, 2)

        # Pagar primera cuota
        cuota1 = cuotas[0]
        cuota1.registrar_pago(cuota1.valor)

        # Factura debe seguir pendiente
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.estado, 'PENDIENTE')

        # Pagar segunda cuota
        cuota2 = cuotas[1]
        cuota2.registrar_pago(cuota2.valor)

        # Factura debe estar pagada
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.estado, 'PAGADA')

    def test_validacion_pago_mayor_saldo(self):
        """Probar que no se puede pagar más del saldo"""
        from creditos_ventas.views import generar_cuotas_venta
        from django.core.exceptions import ValidationError

        cuotas = generar_cuotas_venta(self.invoice, 1)
        cuota = cuotas.first()

        with self.assertRaises(ValidationError):
            cuota.registrar_pago(cuota.valor + 100)