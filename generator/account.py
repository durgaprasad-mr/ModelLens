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

from .credentials import get_replicate_token, save_replicate_token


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
    configured_by_host = bool(settings.REPLICATE_API_TOKEN)
    form = None if configured_by_host else ReplicateForm(request.POST if request.method == "POST" else None)
    if form is not None and request.method == "POST" and form.is_valid():
        save_replicate_token(form.cleaned_data["token"])
        return redirect("provider_settings")
    return render(request, "generator/account.html", {
        "title": "Replicate settings",
        "button": "Save API key",
        "form": form,
        "configured": bool(get_replicate_token()),
    })
