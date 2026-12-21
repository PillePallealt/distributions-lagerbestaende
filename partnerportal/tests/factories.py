from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone

from partnerportal.models import Partner, Product, ReportingPeriod


def create_partner(
    company_name="Beispielpartner GmbH",
    email="partner@example.com",
):
    user = get_user_model().objects.create_user(
        username=email,
        email=email,
        password="test-password-123",
    )
    return Partner.objects.create(
        user=user,
        company_name=company_name,
        contact_name="Max Mustermann",
        contact_email=email,
    )


def create_product(sku="CAT-001", name="Cathejell", unit="Stück"):
    return Product.objects.create(sku=sku, name=name, unit=unit)


def create_open_period(name="test-open"):
    today = timezone.localdate()
    return ReportingPeriod.objects.create(
        name=name,
        quarter_start=today - timedelta(days=90),
        quarter_end=today - timedelta(days=1),
        due_date=today + timedelta(days=5),
    )
