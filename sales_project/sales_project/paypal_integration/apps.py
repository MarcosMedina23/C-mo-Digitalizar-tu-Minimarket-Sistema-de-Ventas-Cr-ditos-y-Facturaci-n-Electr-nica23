from django.apps import AppConfig


class PaypalIntegrationConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'paypal_integration'
    verbose_name = 'Integración PayPal'