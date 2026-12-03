from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from .models import AuthorProfile


class RegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ["username", "email", "first_name", "last_name"]

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        user_model = get_user_model()
        if user_model.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email address already exists.")
        return email


class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(
        label="Registered email address",
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": "you@example.com"}
        ),
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class PasswordResetOTPForm(forms.Form):
    code = forms.CharField(
        required=False,
        max_length=32,
        label="6-digit verification code",
        help_text="The code is valid for 10 minutes.",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "maxlength": "6",
            }
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        timeout_minutes = (settings.PASSWORD_RESET_OTP_TIMEOUT + 59) // 60
        unit = "minute" if timeout_minutes == 1 else "minutes"
        self.fields["code"].help_text = f"The code is valid for {timeout_minutes} {unit}."


class RegistrationOTPForm(forms.Form):
    code = forms.CharField(
        required=False,
        max_length=6,
        label="6-digit verification code",
        help_text="The code is valid for 10 minutes.",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "one-time-code",
                "inputmode": "numeric",
                "pattern": "[0-9]{6}",
                "maxlength": "6",
            }
        ),
    )


class AuthorProfileForm(forms.ModelForm):
    class Meta:
        model = AuthorProfile
        fields = ["bio", "avatar", "website"]
        widgets = {"bio": forms.Textarea(attrs={"rows": 5})}
