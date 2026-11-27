from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password

from users.models import User
from users.validators import normalize_phone, validate_github_url

MAX_AVATAR_SIZE = 5 * 1024 * 1024


class RegisterForm(forms.ModelForm):
    password = forms.CharField(
        label="Пароль",
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    class Meta:
        model = User
        fields = ("name", "surname", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Пользователь с таким email уже зарегистрирован.")
        return email

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password"])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    email = forms.EmailField(label="Email")
    password = forms.CharField(label="Пароль", widget=forms.PasswordInput)

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        self.user = None

    def clean(self):
        cleaned_data = super().clean()
        email = cleaned_data.get("email")
        password = cleaned_data.get("password")
        if email and password:
            self.user = authenticate(
                self.request, username=email.strip().lower(), password=password
            )
            if self.user is None:
                raise forms.ValidationError("Неверный имейл или пароль")
        return cleaned_data


class ProfileEditForm(forms.ModelForm):
    avatar = forms.ImageField(
        label="Аватар",
        required=False,
        widget=forms.FileInput(attrs={"accept": "image/*"}),
    )
    phone = forms.CharField(label="Телефон", max_length=12, required=False)
    github_url = forms.URLField(label="Ссылка на GitHub", required=False, assume_scheme="https")

    class Meta:
        model = User
        fields = ("name", "surname", "avatar", "about", "phone", "github_url", "skills")

        widgets = {
            'skills': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Например: Python, Django, PostgreSQL, Docker, Git',
            }),
        }
        labels = {'skills': 'Навыки'}

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if avatar and hasattr(avatar, "size") and avatar.size > MAX_AVATAR_SIZE:
            raise forms.ValidationError("Размер аватара не должен превышать 5 МБ.")
        return avatar

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data.get("phone"))
        if phone and User.objects.filter(phone=phone).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                "Этот номер телефона уже используется другим пользователем."
            )
        return phone

    def clean_github_url(self):
        github_url = self.cleaned_data.get("github_url", "")
        validate_github_url(github_url)
        return github_url


class ChangePasswordForm(PasswordChangeForm):
    """Форма смены пароля: old_password, new_password1, new_password2."""
