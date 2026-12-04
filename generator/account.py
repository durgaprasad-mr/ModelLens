from hashlib import sha256
from hmac import compare_digest

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_not_required, login_required
from django.contrib.auth.forms import SetPasswordForm
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .credentials import get_provider_token, save_provider_token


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


@login_not_required
@never_cache
@sensitive_post_parameters()
@require_http_methods(["GET", "POST"])
def setup_owner(request):
    user_model = get_user_model()
    if user_model.objects.filter(username="owner").exists():
        return redirect("login")
    form = OwnerSetupForm(user_model(username="owner"), request.POST if request.method == "POST" else None)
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
    provider_forms = []
    for provider, label, form_class in (
        ("replicate", "Replicate", ReplicateForm),
        ("deepseek", "DeepSeek", DeepSeekForm),
    ):
        submitted = request.method == "POST" and request.POST.get("provider", "replicate") == provider
        configured_by_host = bool(getattr(settings, f"{provider.upper()}_API_TOKEN"))
        # Keep the existing Replicate field name available to older forms.
        prefix = "deepseek" if provider == "deepseek" else None
        form = None if configured_by_host else form_class(request.POST if submitted else None, prefix=prefix)
        if submitted and form is not None and form.is_valid():
            save_provider_token(provider, form.cleaned_data["token"])
            return redirect("provider_settings")
        provider_forms.append({
            "key": provider, "name": label, "form": form, "configured": bool(get_provider_token(provider)),
        })
    return render(request, "generator/account.html", {
        "title": "Provider settings",
        "provider_forms": provider_forms,
    })
