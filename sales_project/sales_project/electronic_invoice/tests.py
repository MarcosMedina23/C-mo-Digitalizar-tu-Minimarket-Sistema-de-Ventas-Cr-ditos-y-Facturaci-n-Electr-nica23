from django.test import TestCase
from django.contrib.auth.models import User
from billing.models import Customer, Invoice, Product, Brand, ProductGroup, InvoiceDetail
from electronic_invoice.xml_generator import generar_xml_factura, generar_clave_acceso
from electronic_invoice.signature import firmar_xml


class ElectronicInvoiceTestCase(TestCase):
    """Pruebas para el módulo de facturación electrónica"""

    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )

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
            total=115.00
        )

        InvoiceDetail.objects.create(
            invoice=self.invoice,
            product=self.product,
            quantity=2,
            unit_price=10.00,
            subtotal=20.00
        )

    def test_generar_xml(self):
        """Probar generación de XML"""
        xml = generar_xml_factura(self.invoice)

        self.assertIsNotNone(xml)
        self.assertIn('factura', xml)
        self.assertIn(self.customer.dni, xml)

    def test_generar_clave_acceso(self):
        """Probar generación de clave de acceso"""
        clave = generar_clave_acceso(self.invoice)

        self.assertEqual(len(clave), 49)  # 48 dígitos + verificación
        self.assertTrue(clave.isdigit())

    def test_firmar_xml(self):
        """Probar firma digital del XML"""
        xml = generar_xml_factura(self.invoice)

        # Sin certificado, debería lanzar excepción
        with self.assertRaises(Exception):
            firmar_xml(xml, 'certificado_no_existe.p12', 'password')