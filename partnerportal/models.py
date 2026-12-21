from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


def quarter_details(value):
    quarter = (value.month - 1) // 3 + 1
    start_month = 3 * quarter - 2
    end_month = start_month + 2
    quarter_start = date(value.year, start_month, 1)
    quarter_end = date(value.year, end_month, monthrange(value.year, end_month)[1])
    if end_month == 12:
        due_date = date(value.year + 1, 1, 15)
    else:
        due_date = date(value.year, end_month + 1, 15)
    return quarter, quarter_start, quarter_end, due_date


class ReportingPeriod(models.Model):
    name = models.CharField(max_length=20, unique=True)
    quarter_start = models.DateField()
    quarter_end = models.DateField()
    due_date = models.DateField()

    class Meta:
        ordering = ["-quarter_end"]

    def __str__(self):
        return self.name

    def is_open(self, on_date=None):
        on_date = on_date or timezone.localdate()
        return self.quarter_end <= on_date <= self.due_date

    @classmethod
    def ensure_for_date(cls, on_date):
        quarter, quarter_start, quarter_end, due_date = quarter_details(on_date)
        period, _ = cls.objects.get_or_create(
            name=f"{on_date.year}-Q{quarter}",
            defaults={
                "quarter_start": quarter_start,
                "quarter_end": quarter_end,
                "due_date": due_date,
            },
        )
        return period

    @classmethod
    def active_for_date(cls, on_date):
        current_quarter_month = ((on_date.month - 1) // 3) * 3 + 1
        current_quarter_start = date(on_date.year, current_quarter_month, 1)
        cls.ensure_for_date(on_date)
        cls.ensure_for_date(current_quarter_start - timedelta(days=1))
        return cls.objects.filter(
            quarter_end__lte=on_date,
            due_date__gte=on_date,
        ).order_by("-quarter_end").first()


class Partner(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="partner_profile",
    )
    company_name = models.CharField(max_length=200)
    contact_name = models.CharField(max_length=200)
    contact_email = models.EmailField()
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["company_name"]

    def __str__(self):
        return self.company_name


class Product(models.Model):
    sku = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=200)
    unit = models.CharField(max_length=30, default="Stück")
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sku"]

    def __str__(self):
        return f"{self.sku} – {self.name}"


class Submission(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Entwurf"
        SUBMITTED = "submitted", "Eingereicht"

    partner = models.ForeignKey(
        Partner,
        on_delete=models.PROTECT,
        related_name="submissions",
    )
    period = models.ForeignKey(
        ReportingPeriod,
        on_delete=models.PROTECT,
        related_name="submissions",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-period__quarter_end"]
        constraints = [
            models.UniqueConstraint(
                fields=["partner", "period"],
                name="unique_submission_per_partner_period",
            )
        ]

    def __str__(self):
        return f"{self.partner} – {self.period}"

    @property
    def is_editable(self):
        return self.period.is_open()


class SubmissionItem(models.Model):
    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="submission_items",
    )
    batch = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=200, blank=True)
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal("0.001"))],
    )
    unit = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["product__sku", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["submission", "product", "batch", "location"],
                name="unique_item_per_submission",
            )
        ]

    def __str__(self):
        return f"{self.product} – {self.quantity} {self.unit}"


class AuditLog(models.Model):
    class Action(models.TextChoices):
        DRAFT_SAVED = "draft_saved", "Entwurf gespeichert"
        SUBMITTED = "submitted", "Eingereicht"
        CORRECTED = "corrected", "Korrigiert"

    submission = models.ForeignKey(
        Submission,
        on_delete=models.CASCADE,
        related_name="audit_logs",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="+",
    )
    action = models.CharField(max_length=30, choices=Action.choices)
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.submission} – {self.get_action_display()}"


class ReminderLog(models.Model):
    class Kind(models.TextChoices):
        SEVEN_DAYS = "7_days", "7 Tage vor Frist"
        ONE_DAY = "1_day", "1 Tag vor Frist"

    class Status(models.TextChoices):
        PENDING = "pending", "Ausstehend"
        SENT = "sent", "Gesendet"
        FAILED = "failed", "Fehlgeschlagen"

    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name="reminder_logs",
    )
    period = models.ForeignKey(
        ReportingPeriod,
        on_delete=models.CASCADE,
        related_name="reminder_logs",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    recipient = models.EmailField()
    error = models.TextField(blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["partner", "period", "kind"],
                name="unique_reminder_per_partner_period_kind",
            )
        ]

    def __str__(self):
        return f"{self.partner} – {self.period} – {self.get_kind_display()}"
