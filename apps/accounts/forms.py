from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import User


class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Adresse e-mail", widget=forms.TextInput(attrs={"autocomplete": "username"}))

class SignupForm(forms.Form):
    full_name = forms.CharField(label="Nom complet", max_length=120)
    email = forms.EmailField(label="Adresse e-mail")
    phone = forms.CharField(label="Téléphone", max_length=20)
    password = forms.CharField(label="Mot de passe", min_length=8, widget=forms.PasswordInput)
    accept = forms.BooleanField(label="J'accepte les conditions d'utilisation")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("Un compte existe déjà avec cette adresse.")
        return email

    def save(self):
        d = self.cleaned_data
        first, _, last = d["full_name"].partition(" ")
        return User.objects.create_user(username=d["email"], email=d["email"], password=d["password"],
                                        first_name=first, last_name=last, phone=d["phone"], role=User.Role.AUTOMOBILISTE)
