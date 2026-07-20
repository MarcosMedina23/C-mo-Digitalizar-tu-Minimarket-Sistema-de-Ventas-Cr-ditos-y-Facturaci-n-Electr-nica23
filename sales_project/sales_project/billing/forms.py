from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.forms import inlineformset_factory
from django.core.exceptions import ValidationError
from .models import Brand, Invoice, InvoiceDetail
from shared.validators import validate_only_letters


class SignUpForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={'class': 'form-control'}))
    first_name = forms.CharField(
        max_length=100,
        validators=[validate_only_letters],
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    last_name = forms.CharField(
        max_length=100,
        validators=[validate_only_letters],
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields:
            self.fields[f].widget.attrs['class'] = 'form-control'


class BrandForm(forms.ModelForm):
    class Meta:
        model = Brand
        fields = ['name', 'description', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class InvoiceForm(forms.ModelForm):
    """Formulario para la cabecera de la factura (solo el cliente)."""
    class Meta:
        model = Invoice
        fields = ['customer']
        widgets = {
            'customer': forms.Select(attrs={'class': 'form-select'}),
        }


InvoiceDetailFormSet = inlineformset_factory(
    Invoice,
    InvoiceDetail,
    fields=['product', 'quantity', 'unit_price'],
    extra=3,
    can_delete=True,
    widgets={
        'product': forms.Select(attrs={'class': 'form-select'}),
        'quantity': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
        'unit_price': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
    }
)


# ============================================
# 🆕 FORMULARIO PARA FACTURAS CON CRÉDITO
# ============================================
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