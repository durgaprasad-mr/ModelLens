from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("terms/", views.terms, name="terms"),
    path("health/", views.health, name="health"),
    path("api/generations/", views.create_generation, name="create_generation"),
    path("api/generations/<uuid:public_id>/", views.generation_status, name="generation_status"),
    path("api/generations/<uuid:public_id>/models/<slug:model_key>/retry/", views.retry_model, name="retry_model"),
    path("api/generations/<uuid:public_id>/models/<slug:model_key>/images/<uuid:image_id>/",
         views.comparison_image, name="comparison_image"),
    path("api/history/", views.history, name="generation_history"),
    path("generate/", views.generate, name="generate"),
    path("results/<int:request_id>/", views.results, name="results"),
]
