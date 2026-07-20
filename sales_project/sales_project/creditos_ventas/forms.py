from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from billing.models import Invoice
from .models import CuotaVenta, PagoCuotaVenta


class InvoiceCreditoForm(forms.ModelForm):
    """Formulario para crear factura con opción de contado o crédito"""
    
    tipo_pago = forms.ChoiceField(
        choices=Invoice.TIPO_PAGO_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'}),
        label='Tipo de Pago'
    )
    numero_cuotas = forms.IntegerField(
        min_value=1,
        required=False,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'placeholder': 'Número de cuotas'
        }),
        label='Número de Cuotas'
    )
    
    class Meta:
        model = Invoice
        fields = ['customer', 'tipo_pago']
        widgets = {
            'customer': forms.Select(attrs={'class': 'form-select'}),
        }
    
    def clean(self):
        cleaned_data = super().clean()
        tipo_pago = cleaned_data.get('tipo_pago')
        numero_cuotas = cleaned_data.get('numero_cuotas')
        
        if tipo_pago == 'CREDITO':
            if not numero_cuotas or numero_cuotas < 1:
                self.add_error('numero_cuotas', 'Para crédito debe especificar el número de cuotas (mínimo 1).')
            elif numero_cuotas > 36:
                self.add_error('numero_cuotas', 'El número máximo de cuotas es 36.')
        
        return cleaned_data


class PagoCuotaVentaForm(forms.ModelForm):
    """Formulario para registrar pago de cuota - CORREGIDO"""
    
    class Meta:
        model = PagoCuotaVenta
        fields = ['fecha', 'valor', 'observacion']
        widgets = {
            'fecha': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
                'value': timezone.now().date().isoformat()
            }),
            'valor': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '0.00'
            }),
            'observacion': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 2,
                'placeholder': 'Observación opcional'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        self.cuota = kwargs.pop('cuota', None)
        super().__init__(*args, **kwargs)
    
    def clean_valor(self):
        valor = self.cleaned_data.get('valor')
        
        # ⚠️ CORREGIDO: Validar que valor no sea None
        if valor is None:
            raise ValidationError('El valor del pago es requerido.')
        
        if valor <= 0:
            raise ValidationError('El valor del pago debe ser mayor a 0.')
        
        if self.cuota and valor > self.cuota.saldo:
            raise ValidationError(
                f'El monto ({valor}) excede el saldo disponible ({self.cuota.saldo}).'
            )
        
        return valor