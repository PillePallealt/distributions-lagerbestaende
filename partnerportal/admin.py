from django.contrib import admin

from .models import (
    AuditLog,
    Partner,
    Product,
    ReminderLog,
    ReportingPeriod,
    Submission,
    SubmissionItem,
)


@admin.register(Partner)
class PartnerAdmin(admin.ModelAdmin):
    list_display = ["company_name", "contact_name", "contact_email", "active", "user"]
    list_filter = ["active"]
    search_fields = ["company_name", "contact_name", "contact_email", "user__username"]
    autocomplete_fields = ["user"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["sku", "name", "unit", "active"]
    list_filter = ["active"]
    search_fields = ["sku", "name"]


@admin.register(ReportingPeriod)
class ReportingPeriodAdmin(admin.ModelAdmin):
    list_display = ["name", "quarter_start", "quarter_end", "due_date"]


class SubmissionItemInline(admin.TabularInline):
    model = SubmissionItem
    extra = 0
    autocomplete_fields = ["product"]


@admin.register(Submission)
class SubmissionAdmin(admin.ModelAdmin):
    list_display = ["partner", "period", "status", "submitted_at", "updated_at"]
    list_filter = ["status", "period", "partner"]
    search_fields = ["partner__company_name", "period__name"]
    readonly_fields = ["created_at", "updated_at"]
    inlines = [SubmissionItemInline]


@admin.register(ReminderLog)
class ReminderLogAdmin(admin.ModelAdmin):
    list_display = ["partner", "period", "kind", "status", "recipient", "sent_at"]
    list_filter = ["status", "kind", "period"]
    search_fields = ["partner__company_name", "recipient"]
    readonly_fields = [
        "partner",
        "period",
        "kind",
        "status",
        "recipient",
        "error",
        "sent_at",
        "created_at",
        "updated_at",
    ]

    def has_add_permission(self, request):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["submission", "actor", "action", "created_at"]
    list_filter = ["action", "created_at"]
    search_fields = ["submission__partner__company_name", "actor__username"]
    readonly_fields = ["submission", "actor", "action", "details", "created_at"]

    def has_add_permission(self, request):
        return False
