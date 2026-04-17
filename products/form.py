from django import forms
from .models import Promocode

class PromocodeForm(forms.ModelForm):
    class Meta:
        model = Promocode
        fields = "__all__"