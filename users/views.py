from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views import View
from .forms import SignUpForm, ProfileUpdateForm
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Cash
from django.http import JsonResponse
from decimal import Decimal


class SignUpView(View):
    def get(self, request):
        form = SignUpForm()
        return render(request, 'registration/signup.html', {'form':form})

    def post(self, request):
        form = SignUpForm(request.POST, request.FILES)
        if form.is_valid():
            user = form.save(commit=False)
            raw_password = form.cleaned_data.get('password')
            user.set_password(raw_password)
            user.save()
            return redirect('index')
        return render(request, 'registration/register.html', {'form': form})


class LoginView(View):
    def get(self, request):
        form = AuthenticationForm(request=request)
        return render(request, "registration/login.html", {"form": form})

    def post(self, request):
        form = AuthenticationForm(request=request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect("index")
        return render(request,"registration/login.html",{"form": form}, )


class ProfileView(LoginRequiredMixin, View):
    def get(self, request, id):
        # defaults qismi yangi obyekt yaratilgandagina ishlaydi
        cash, _ = Cash.objects.get_or_create(
            user=request.user,
            defaults={
                'card_number': 0,        # Majburiy maydon uchun vaqtinchalik qiymat
                'card_date': '2030-01-01', # Majburiy maydon uchun vaqtinchalik sana
                'amount': 0
            }
        )
        
        context = {
            'card_number': cash.card_number,
            'card_date': cash.card_date,
            'cvv': cash.cvv,
            'amount': cash.amount,
        }
        return render(request, "profile.html", context=context)
    


class ProfileUpdateView(LoginRequiredMixin, View):
    def get(self, request, id):
        form = ProfileUpdateForm(instance=request.user)
        return render(request, "registration/profile_update.html", {"form": form})

    def post(self, request, id):
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            user = form.save() # Ham user, ham hamyon (cash) saqlanadi
            
            if form.cleaned_data.get("new_password"):
                update_session_auth_hash(request, user)
                
            return redirect('profile', id=id)

        return render(request, "registration/profile_update.html", {"form": form})


def add_cash(request):
    if request.method == "POST":
        amount_input = request.POST.get('amount', '0')
        
        try:
            clean_amount = Decimal(amount_input)
        except:
            return JsonResponse({'status': 400, 'message': 'Invalid amount'})

        cash = request.user.balance
        cash.amount += clean_amount 
        cash.save()
        
        return JsonResponse({'status': 200, 'amount': float(cash.amount)})