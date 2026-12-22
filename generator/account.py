from hashlib import sha256
from hmac import compare_digest

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_not_required, login_required
from django.contrib.auth.forms import SetPasswordForm, UserCreationForm
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .credentials import account_scope, get_environment_provider_token, get_provider_token, save_provider_token


class OwnerSetupForm(SetPasswordForm):
    setup_code = forms.CharField(
        label="One-time setup code",
        max_length=64,
        widget=forms.PasswordInput(attrs={"autocomplete": "off"}),
    )
    field_order = ["setup_code", "new_password1", "new_password2"]

    def clean_setup_code(self):
        entered = sha256(self.cleaned_data["setup_code"].encode()).hexdigest()
        expected = settings.MODELLENS_OWNER_SETUP_HASH
        if not expected or not compare_digest(entered, expected):
            raise forms.ValidationError("Enter the one-time setup code from your chat.")
        return self.cleaned_data["setup_code"]


class ReplicateForm(forms.Form):
    token = forms.RegexField(
        regex=r"\Ar8_[A-Za-z0-9_\-]{20,120}\Z",
        label="Replicate API key",
        max_length=123,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "autocapitalize": "off", "spellcheck": "false"}),
        error_messages={"invalid": "Enter the full Replicate API key."},
    )


class DeepSeekForm(forms.Form):
    token = forms.RegexField(
        regex=r"\Ask-[A-Za-z0-9_-]{16,120}\Z",
        label="DeepSeek API key",
        max_length=123,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "autocapitalize": "off", "spellcheck": "false"}),
        error_messages={"invalid": "Enter the full DeepSeek API key."},
    )


class CloudflareForm(forms.Form):
    account_id = forms.RegexField(
        regex=r"\A[a-fA-F0-9]{32}\Z",
        label="Cloudflare Account ID",
        max_length=32,
        widget=forms.TextInput(attrs={"autocapitalize": "off", "spellcheck": "false"}),
        error_messages={"invalid": "Enter the 32-character Cloudflare Account ID."},
    )
    token = forms.RegexField(
        regex=r"\A[A-Za-z0-9_-]{20,256}\Z",
        label="Cloudflare Workers AI token",
        max_length=256,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password", "autocapitalize": "off", "spellcheck": "false"}),
        error_messages={"invalid": "Enter the full Cloudflare Workers AI token."},
    )


class SignupForm(UserCreationForm):
    def clean_username(self):
        username = self.cleaned_data["username"]
        if username.casefold() == "owner":
            raise forms.ValidationError("Choose a different username.")
        return super().clean_username()


@login_not_required
@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def signup(request):
    if not settings.MODELLENS_PUBLIC_ACCESS:
        raise Http404
    if request.user.is_authenticated:
        return redirect("home")
    form = SignupForm(request.POST if request.method == "POST" else None)
    status = 200
    if request.method == "POST":
        key = "modellens:signup:" + request.META.get("REMOTE_ADDR", "unknown")
        cache.add(key, 0, timeout=600)
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, timeout=600)
            attempts = 1
        if attempts > 25:
            form.add_error(None, "Too many signup attempts. Please try again in a few minutes.")
            status = 429
        elif form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()
            except IntegrityError:
                form.add_error("username", "Choose a different username.")
            else:
                login(request, user)
                return redirect("provider_settings")
    return render(request, "generator/account.html", {
        "title": "Create a ModelLens account",
        "button": "Create account",
        "form": form,
        "signup_page": True,
    }, status=status)


@login_not_required
@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def setup_owner(request):
    user_model = get_user_model()
    if user_model.objects.filter(username="owner").exists():
        return redirect("login")
    form = OwnerSetupForm(user_model(username="owner"), request.POST if request.method == "POST" else None)
    if request.method == "POST":
        # The setup code is a bearer secret until the owner exists; slow down guessing.
        key = "modellens:owner-setup:" + request.META.get("REMOTE_ADDR", "unknown")
        cache.add(key, 0, timeout=600)
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, timeout=600)
            attempts = 1
        if attempts > 10:
            form.add_error(None, "Too many setup attempts. Please try again in a few minutes.")
            return render(request, "generator/account.html", {
                "title": "Set up ModelLens", "button": "Set password", "form": form,
            }, status=429)
    if request.method == "POST" and form.is_valid():
        user = form.save(commit=False)
        try:
            with transaction.atomic():
                user.save(force_insert=True)
        except IntegrityError:
            if user_model.objects.filter(username="owner").exists():
                return redirect("login")
            raise
        login(request, user)
        return redirect("provider_settings")
    return render(request, "generator/account.html", {
        "title": "Set up ModelLens", "button": "Set password", "form": form,
    })


@login_required
@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def provider_settings(request):
    account_id = account_scope(request.user)
    provider_forms = []
    for provider, label, form_class in (
        ("cloudflare", "Cloudflare Workers AI", CloudflareForm),
        ("replicate", "Replicate", ReplicateForm),
        ("deepseek", "DeepSeek", DeepSeekForm),
    ):
        submitted = request.method == "POST" and request.POST.get("provider", "replicate") == provider
        configured_by_host = account_id is None and bool(get_environment_provider_token(provider))
        # Keep the existing Replicate field name available to older forms.
        prefix = None if provider == "replicate" else provider
        form = None if configured_by_host else form_class(request.POST if submitted else None, prefix=prefix)
        if submitted and form is not None and form.is_valid():
            credential = form.cleaned_data["token"]
            if provider == "cloudflare":
                credential = f"{form.cleaned_data['account_id'].lower()}:{credential}"
            save_provider_token(provider, credential, account_id)
            return redirect("provider_settings")
        provider_forms.append({
            "key": provider, "name": label, "form": form, "configured": bool(get_provider_token(provider, account_id)),
        })
    return render(request, "generator/account.html", {
        "title": "Provider settings",
        "provider_forms": provider_forms,
    })
