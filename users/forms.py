from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class UserRegistrationForm(UserCreationForm):
    """
    Registration form.

    How it works: creates a user with email + password.
    We will set `is_active=False` in the view and send an activation link by email.
    """

    class Meta:
        model = User
        fields = ("email",)


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "avatar", "phone", "country")

