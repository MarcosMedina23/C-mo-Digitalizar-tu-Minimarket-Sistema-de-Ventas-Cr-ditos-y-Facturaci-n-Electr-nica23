from django import forms


class EmailTestForm(forms.Form):
    """Formulario para probar envío de correos"""
    email = forms.EmailField(
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'ejemplo@correo.com'
        }),
        label='Correo de prueba'
    )
    mensaje = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Escribe tu mensaje aquí...'
        }),
        label='Mensaje',
        required=False
    )