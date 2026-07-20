from django import forms


class PayPalCheckoutForm(forms.Form):
    """Formulario para checkout con PayPal"""
    
    invoice_id = forms.IntegerField(
        widget=forms.HiddenInput(),
        required=True
    )
    monto = forms.DecimalField(
        widget=forms.HiddenInput(),
        required=True
    )