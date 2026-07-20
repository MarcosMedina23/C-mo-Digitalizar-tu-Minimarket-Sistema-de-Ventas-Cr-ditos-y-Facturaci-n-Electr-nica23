from django import forms


class ElectronicInvoiceForm(forms.Form):
    """Formulario para generar factura electrónica"""
    
    invoice_id = forms.IntegerField(
        widget=forms.HiddenInput(),
        required=True
    )
    generar_xml = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label='Generar archivo XML'
    )
    firmar = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label='Firmar digitalmente'
    )
    enviar_email = forms.BooleanField(
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        label='Enviar por email al cliente'
    )