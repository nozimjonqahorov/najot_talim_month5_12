from django import forms
from .models import CustomUser, Cash
from django.forms import ValidationError


class SignUpForm(forms.ModelForm):
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'placeholder': 'parolni kiriting'})
    )
    password2 = forms.CharField(
        label='parolni tasdiqlash',
        widget=forms.PasswordInput(attrs={'placeholder': 'parolni qayta kiriting'})
    )
    
    # Karta ma'lumotlari uchun yangi maydonlar
    card_number = forms.CharField(
        max_length=16, 
        widget=forms.TextInput(attrs={'placeholder': '16 xonali karta raqami'})
    )
    card_date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'}),
        label="Amal qilish muddati"
    )
    cvv = forms.CharField(
        max_length=3, 
        widget=forms.TextInput(attrs={'placeholder': '123'})
    )

    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'username', 'photo']

    def clean_password(self):
        password = self.cleaned_data.get('password')
        if password and len(password) < 8:
            raise ValidationError("parol kamida 8ta belgidan iborat bo'lishi kerak")
        return password

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        password2 = cleaned_data.get('password2')

        if password and password2 and password != password2:
            raise ValidationError("parollar mos emas")
        return cleaned_data

    def save(self, commit=True):
        # 1. Userni yaratamiz (lekin bazaga saqlamay turamiz)
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password'])
        
        if commit:
            user.save()  # User bazaga saqlandi (ID paydo bo'ldi)
            
            # 2. Shu user uchun Cash (hamyon) yaratamiz
            Cash.objects.create(
                user=user,
                card_number=self.cleaned_data.get('card_number'),
                card_date=self.cleaned_data.get('card_date'),
                cvv=self.cleaned_data.get('cvv'),
                amount=0.00
            )
        return user

class ProfileUpdateForm(forms.ModelForm):
    new_password = forms.CharField(
        required=False,
        widget=forms.PasswordInput(attrs={'placeholder': 'Yangi parol'}),
        label="Yangi parol"
    )
    
    # Karta maydonlarini qo'shing
    card_number = forms.CharField(label="Karta raqami")
    card_date = forms.DateField(label="Amal qilish muddati", widget=forms.DateInput(attrs={'type': 'date'}))
    cvv = forms.CharField(label="CVV", required=False)

    class Meta:
        model = CustomUser
        fields = ['first_name', 'last_name', 'email', 'phone_number', 'username', 'photo']
        # ... widgets qismi o'zgarishsiz qoladi

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Mavjud karta ma'lumotlarini formaga yuklash
        if hasattr(self.instance, 'balance'):
            self.fields['card_number'].initial = self.instance.balance.card_number
            self.fields['card_date'].initial = self.instance.balance.card_date
            self.fields['cvv'].initial = self.instance.balance.cvv

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.cleaned_data.get("new_password"):
            user.set_password(self.cleaned_data["new_password"])
        
        if commit:
            user.save()
            # Karta ma'lumotlarini ham saqlaymiz
            cash, _ = Cash.objects.get_or_create(user=user)
            cash.card_number = self.cleaned_data.get('card_number')
            cash.card_date = self.cleaned_data.get('card_date')
            cash.cvv = self.cleaned_data.get('cvv')
            cash.save()
        return user