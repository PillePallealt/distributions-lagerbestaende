import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.text import slugify
from django.views import View
from django.views.generic import DetailView

from .forms import ExportFilterForm, SubmissionItemFormSet
from .models import AuditLog, ReportingPeriod, Submission, SubmissionItem


class PartnerRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        profile = getattr(self.request.user, "partner_profile", None)
        return bool(
            self.request.user.is_active
            and profile
            and profile.active
        )


@login_required
def dashboard(request):
    profile = getattr(request.user, "partner_profile", None)
    if not profile or not profile.active:
        if request.user.is_staff:
            return redirect("staff_export")
        raise PermissionDenied

    today = timezone.localdate()
    period = ReportingPeriod.active_for_date(today)
    submission = None
    if period:
        submission = Submission.objects.filter(
            partner=profile,
            period=period,
        ).first()
    submissions = Submission.objects.filter(partner=profile).select_related(
        "period"
    ).prefetch_related("items__product")
    return render(
        request,
        "dashboard.html",
        {
            "profile": profile,
            "period": period,
            "submission": submission,
            "submissions": submissions,
            "today": today,
        },
    )


class SubmissionDetailView(PartnerRequiredMixin, DetailView):
    model = Submission
    template_name = "submission_detail.html"
    context_object_name = "submission"

    def get_queryset(self):
        return Submission.objects.filter(
            partner=self.request.user.partner_profile
        ).select_related("period", "partner").prefetch_related("items__product")


class SubmissionEditView(PartnerRequiredMixin, View):
    template_name = "submission_form.html"

    def get_submission(self):
        profile = self.request.user.partner_profile
        if self.kwargs.get("pk"):
            return get_object_or_404(
                Submission.objects.select_related("period"),
                pk=self.kwargs["pk"],
                partner=profile,
            )
        period = get_object_or_404(ReportingPeriod, pk=self.kwargs["period_id"])
        if not period.is_open():
            raise PermissionDenied
        submission, _ = Submission.objects.get_or_create(
            partner=profile,
            period=period,
        )
        return submission

    def render_form(self, request, submission, formset):
        return render(
            request,
            self.template_name,
            {"submission": submission, "formset": formset},
        )

    def get(self, request, *args, **kwargs):
        submission = self.get_submission()
        if not submission.is_editable:
            raise PermissionDenied
        formset = SubmissionItemFormSet(instance=submission, prefix="items")
        return self.render_form(request, submission, formset)

    def post(self, request, *args, **kwargs):
        submission = self.get_submission()
        if not submission.is_editable:
            raise PermissionDenied
        formset = SubmissionItemFormSet(
            request.POST,
            instance=submission,
            prefix="items",
        )
        action = request.POST.get("action")
        if formset.is_valid() and action in {"save", "submit"}:
            if action == "save" and submission.status == Submission.Status.SUBMITTED:
                raise PermissionDenied
            previous_status = submission.status
            has_items = any(
                form.cleaned_data and not form.cleaned_data.get("DELETE", False)
                for form in formset.forms
            )
            if action == "submit" and not has_items:
                messages.error(request, "Bitte erfassen Sie mindestens eine Position.")
            else:
                formset.save()
                if action == "submit":
                    submission.status = Submission.Status.SUBMITTED
                    submission.submitted_at = timezone.now()
                    submission.save(
                        update_fields=["status", "submitted_at", "updated_at"]
                    )
                    audit_action = (
                        AuditLog.Action.CORRECTED
                        if previous_status == Submission.Status.SUBMITTED
                        else AuditLog.Action.SUBMITTED
                    )
                    success_message = (
                        "Die Korrektur wurde eingereicht."
                        if previous_status == Submission.Status.SUBMITTED
                        else "Die Lagerstandsmeldung wurde eingereicht."
                    )
                else:
                    submission.save(update_fields=["updated_at"])
                    audit_action = AuditLog.Action.DRAFT_SAVED
                    success_message = "Der Entwurf wurde gespeichert."
                AuditLog.objects.create(
                    submission=submission,
                    actor=request.user,
                    action=audit_action,
                    details={"item_count": submission.items.count()},
                )
                messages.success(request, success_message)
                return redirect("submission_detail", pk=submission.pk)
        return self.render_form(request, submission, formset)


def csv_safe(value):
    if value is None:
        return ""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
        return f"'{text}"
    return text


class StaffExportView(LoginRequiredMixin, UserPassesTestMixin, View):
    template_name = "staff_export.html"

    def test_func(self):
        return self.request.user.is_active and self.request.user.is_staff

    def filtered_items(self, form):
        items = SubmissionItem.objects.filter(
            submission__status=Submission.Status.SUBMITTED
        ).select_related(
            "submission__partner__user",
            "submission__period",
            "product",
        )
        if form.is_valid():
            period = form.cleaned_data.get("period")
            partner = form.cleaned_data.get("partner")
            if period:
                items = items.filter(submission__period=period)
            if partner:
                items = items.filter(submission__partner=partner)
        return items.order_by(
            "submission__partner__company_name",
            "submission__period__quarter_end",
            "product__sku",
            "id",
        )

    def csv_response(self, items, period):
        filename_period = slugify(period.name) if period else "alle-quartale"
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = (
            f'attachment; filename="cathejell-lagerbestaende-{filename_period}.csv"'
        )
        response.write("\ufeff")
        writer = csv.writer(response, delimiter=";")
        writer.writerow(
            [
                "Partner",
                "Ansprechpartner",
                "E-Mail",
                "Quartal",
                "Produkt-Nr.",
                "Produkt",
                "Charge",
                "Lagerort",
                "Menge",
                "Einheit",
                "Stichtag",
                "Eingereicht am",
            ]
        )
        for item in items:
            submission = item.submission
            submitted_at = ""
            if submission.submitted_at:
                submitted_at = timezone.localtime(submission.submitted_at).strftime(
                    "%d.%m.%Y %H:%M"
                )
            writer.writerow(
                [
                    csv_safe(submission.partner.company_name),
                    csv_safe(submission.partner.contact_name),
                    csv_safe(submission.partner.contact_email),
                    csv_safe(submission.period.name),
                    csv_safe(item.product.sku),
                    csv_safe(item.product.name),
                    csv_safe(item.batch),
                    csv_safe(item.location),
                    csv_safe(item.quantity),
                    csv_safe(item.unit),
                    submission.period.quarter_end.strftime("%d.%m.%Y"),
                    submitted_at,
                ]
            )
        return response

    def get(self, request, *args, **kwargs):
        form = ExportFilterForm(request.GET or None)
        items = self.filtered_items(form)
        period = form.cleaned_data.get("period") if form.is_valid() else None
        if request.GET.get("export") == "csv" and form.is_valid():
            return self.csv_response(items, period)
        return render(
            request,
            self.template_name,
            {"form": form, "items": items[:200]},
        )
