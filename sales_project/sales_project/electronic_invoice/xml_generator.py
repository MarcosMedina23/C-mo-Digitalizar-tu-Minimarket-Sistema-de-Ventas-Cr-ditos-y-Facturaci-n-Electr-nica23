from datetime import datetime
from decimal import Decimal
from django.utils import timezone
from django.conf import settings
import xml.etree.ElementTree as ET
from xml.dom import minidom


def generar_xml_factura(invoice):
    """
    Genera el archivo XML para facturación electrónica según el formato SRI
    """
    
    # Crear el elemento raíz
    root = ET.Element('factura')
    root.set('id', f'comprobante{invoice.id}')
    root.set('version', '1.0.0')
    
    # Información de la factura
    info_tributaria = ET.SubElement(root, 'infoTributaria')
    ET.SubElement(info_tributaria, 'ambiente').text = settings.SRI_AMBIENTE
    ET.SubElement(info_tributaria, 'tipoEmision').text = settings.SRI_TIPO_EMISION
    ET.SubElement(info_tributaria, 'razonSocial').text = 'Minimarket Murciélago S.A.'
    ET.SubElement(info_tributaria, 'ruc').text = '1234567890001'
    ET.SubElement(info_tributaria, 'claveAcceso').text = generar_clave_acceso(invoice)
    
    # Información de la factura
    info_factura = ET.SubElement(root, 'infoFactura')
    ET.SubElement(info_factura, 'fechaEmision').text = invoice.invoice_date.strftime('%d/%m/%Y')
    ET.SubElement(info_factura, 'dirEstablecimiento').text = 'Av. Principal #123, Quito'
    ET.SubElement(info_factura, 'contribuyenteEspecial').text = 'CONTRIBUIDOR ESPECIAL'
    ET.SubElement(info_factura, 'obligadoContabilidad').text = 'SI'
    ET.SubElement(info_factura, 'tipoIdentificacionComprador').text = '04'
    ET.SubElement(info_factura, 'identificacionComprador').text = invoice.customer.dni
    ET.SubElement(info_factura, 'razonSocialComprador').text = invoice.customer.full_name
    ET.SubElement(info_factura, 'totalSinImpuestos').text = str(invoice.subtotal)
    ET.SubElement(info_factura, 'totalDescuento').text = '0.00'
    
    # Detalles de la factura
    detalles = ET.SubElement(root, 'detalles')
    for detail in invoice.details.all():
        detalle = ET.SubElement(detalles, 'detalle')
        ET.SubElement(detalle, 'codigoPrincipal').text = str(detail.product.id)
        ET.SubElement(detalle, 'descripcion').text = detail.product.name
        ET.SubElement(detalle, 'cantidad').text = str(detail.quantity)
        ET.SubElement(detalle, 'precioUnitario').text = str(detail.unit_price)
        ET.SubElement(detalle, 'descuento').text = '0.00'
        ET.SubElement(detalle, 'precioTotalSinImpuesto').text = str(detail.subtotal)
    
    # Impuestos
    impuestos = ET.SubElement(root, 'impuestos')
    impuesto = ET.SubElement(impuestos, 'impuesto')
    ET.SubElement(impuesto, 'codigo').text = '2'
    ET.SubElement(impuesto, 'codigoPorcentaje').text = '2'
    ET.SubElement(impuesto, 'tarifa').text = '15.00'
    ET.SubElement(impuesto, 'baseImponible').text = str(invoice.subtotal)
    ET.SubElement(impuesto, 'valor').text = str(invoice.tax)
    
    # Total
    ET.SubElement(root, 'valorTotal').text = str(invoice.total)
    
    # Formatear XML
    xml_str = ET.tostring(root, encoding='unicode')
    dom = minidom.parseString(xml_str)
    pretty_xml = dom.toprettyxml(indent='  ')
    
    return pretty_xml


def generar_clave_acceso(invoice):
    """
    Genera la clave de acceso para la factura electrónica
    """
    fecha = invoice.invoice_date
    ruc = '1234567890001'
    tipo_comprobante = '01'
    ambiente = settings.SRI_AMBIENTE
    emision = settings.SRI_TIPO_EMISION
    
    fecha_str = fecha.strftime('%d%m%Y')
    secuencia = str(invoice.id).zfill(9)
    
    clave_base = f"{fecha_str}{tipo_comprobante}{ruc}{ambiente}{emision}{secuencia}"
    
    total = 0
    for i, char in enumerate(clave_base):
        total += int(char) * (2 if i % 2 == 0 else 1)
    
    digito = (10 - (total % 10)) % 10
    
    return f"{clave_base}{digito}"