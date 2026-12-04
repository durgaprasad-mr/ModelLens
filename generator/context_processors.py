from django.conf import settings


def site_contact(request):
    return {"contact_email": settings.MODELLENS_CONTACT_EMAIL}
