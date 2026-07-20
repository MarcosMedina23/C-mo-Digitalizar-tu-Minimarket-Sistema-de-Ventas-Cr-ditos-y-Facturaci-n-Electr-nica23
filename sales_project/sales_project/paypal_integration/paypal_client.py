import paypalrestsdk
from django.conf import settings


def get_paypal_client():
    """Configurar y retornar el cliente de PayPal"""
    
    # ⚠️ VERIFICAR CREDENCIALES
    if settings.PAYPAL_CLIENT_ID == 'tu_client_id' or settings.PAYPAL_CLIENT_ID == 'AbC123Xyz456...':
        print('⚠️ PayPal: Credenciales no configuradas correctamente.')
        return None
    
    paypalrestsdk.configure({
        "mode": settings.PAYPAL_MODE,
        "client_id": settings.PAYPAL_CLIENT_ID,
        "client_secret": settings.PAYPAL_CLIENT_SECRET,
    })
    
    return paypalrestsdk


def crear_pago_paypal(invoice_id, monto, return_url, cancel_url):
    """Crear un pago con PayPal"""
    
    client = get_paypal_client()
    
    if not client:
        print('❌ PayPal: Cliente no configurado.')
        return None
    
    try:
        payment = client.Payment({
            "intent": "sale",
            "payer": {
                "payment_method": "paypal"
            },
            "redirect_urls": {
                "return_url": return_url,
                "cancel_url": cancel_url
            },
            "transactions": [{
                "item_list": {
                    "items": [{
                        "name": f"Factura #{invoice_id}",
                        "sku": f"INV-{invoice_id}",
                        "price": str(monto),
                        "currency": "USD",
                        "quantity": 1
                    }]
                },
                "amount": {
                    "total": str(monto),
                    "currency": "USD"
                },
                "description": f"Pago de factura #{invoice_id}"
            }]
        })
        
        if payment.create():
            print(f'✅ PayPal: Pago creado exitosamente. ID: {payment.id}')
            return payment
        else:
            print(f'❌ PayPal Error: {payment.error}')
            return None
            
    except Exception as e:
        print(f'❌ PayPal Exception: {str(e)}')
        return None


def ejecutar_pago_paypal(payment_id, payer_id):
    """Ejecutar un pago aprobado en PayPal"""
    
    client = get_paypal_client()
    
    if not client:
        print('❌ PayPal: Cliente no configurado.')
        return None
    
    try:
        payment = client.Payment.find(payment_id)
        
        if payment.execute({"payer_id": payer_id}):
            print(f'✅ PayPal: Pago ejecutado exitosamente. ID: {payment.id}')
            return payment
        else:
            print(f'❌ PayPal Error: {payment.error}')
            return None
            
    except Exception as e:
        print(f'❌ PayPal Exception: {str(e)}')
        return None