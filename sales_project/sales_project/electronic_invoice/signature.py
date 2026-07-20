from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509 import load_pem_x509_certificate
from cryptography.hazmat.backends import default_backend
from django.conf import settings
import xml.etree.ElementTree as ET
import base64
import os


def firmar_xml(xml_content, certificado_path=None, password=None):
    """
    Firma digitalmente un archivo XML usando un certificado PKCS#12
    """
    
    if certificado_path is None:
        certificado_path = settings.SRI_CERTIFICADO_PATH
    
    if password is None:
        password = settings.SRI_CERTIFICADO_PASSWORD
    
    if not os.path.exists(certificado_path):
        raise FileNotFoundError(f'Certificado no encontrado: {certificado_path}')
    
    try:
        with open(certificado_path, 'rb') as f:
            p12_data = f.read()
        
        private_key, certificate, additional_certificates = pkcs12.load_key_and_certificates(
            p12_data,
            password.encode('utf-8'),
            default_backend()
        )
        
        root = ET.fromstring(xml_content)
        
        signature_element = ET.SubElement(root, 'firma')
        ET.SubElement(signature_element, 'firma').text = 'Firma digital'
        
        xml_str = ET.tostring(root, encoding='utf-8')
        signature = private_key.sign(
            xml_str,
            padding.PKCS1v15(),
            hashes.SHA256()
        )
        
        signature_b64 = base64.b64encode(signature).decode('utf-8')
        
        ET.SubElement(signature_element, 'valor').text = signature_b64
        
        from xml.dom import minidom
        dom = minidom.parseString(ET.tostring(root, encoding='unicode'))
        return dom.toprettyxml(indent='  ')
        
    except Exception as e:
        raise Exception(f'Error al firmar el XML: {str(e)}')