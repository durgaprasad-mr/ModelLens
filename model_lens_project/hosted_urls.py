from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from generator.account import provider_settings, setup_owner, signup
from .urls import urlpatterns as app_urls


urlpatterns = [
    path("account/setup/", setup_owner, name="setup_owner"),
    path("account/signup/", signup, name="signup"),
    path("account/login/", LoginView.as_view(
        template_name="generator/account.html",
        extra_context={"title": "Sign in to ModelLens", "button": "Sign in", "login_page": True},
    ), name="login"),
    path("account/logout/", LogoutView.as_view(), name="logout"),
    path("account/replicate/", provider_settings, name="provider_settings"),
    *app_urls,
]
