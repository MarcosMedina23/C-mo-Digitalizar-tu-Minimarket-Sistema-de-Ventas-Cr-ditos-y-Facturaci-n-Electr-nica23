from django.test import TestCase
from django.contrib.auth.models import User
from decimal import Decimal
from billing.models import Supplier, Product, Brand, ProductGroup
from purchasing.models import Purchase, PurchaseDetail
from creditos_compras.models import CuotaCompra, PagoCuotaCompra


class CreditosComprasTestCase(TestCase):
    """Pruebas para el módulo de créditos de compras"""

    def setUp(self):
        # Crear usuario
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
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

        self.supplier = Supplier.objects.create(
            name='Test Supplier',
            email='supplier@test.com'
        )

        self.purchase = Purchase.objects.create(
            supplier=self.supplier,
            document_number='FAC-001',
            subtotal=100.00,
            tax=15.00,
            total=115.00,
            tipo_pago='CREDITO',
            saldo=115.00,
            estado='PENDIENTE'
        )

    def test_crear_cuotas_compra(self):
        """Probar creación de cuotas de compra"""
        from creditos_compras.views import generar_cuotas_compra
        cuotas = generar_cuotas_compra(self.purchase, 3)

        self.assertEqual(cuotas.count(), 3)
        self.assertEqual(self.purchase.cuotas.count(), 3)

    def test_registrar_pago_cuota_compra(self):
        """Probar registro de pago de cuota de compra"""
        from creditos_compras.views import generar_cuotas_compra
        cuotas = generar_cuotas_compra(self.purchase, 3)

        cuota = cuotas.first()
        cuota.registrar_pago(50.00)

        self.assertEqual(cuota.saldo, cuota.valor - 50.00)
        self.assertEqual(PagoCuotaCompra.objects.count(), 1)