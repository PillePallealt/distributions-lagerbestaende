from datetime import date, timedelta

from axes.utils import reset
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from partnerportal.models import AuditLog, ReportingPeriod, Submission, SubmissionItem
from partnerportal.tests.factories import (
    create_open_period,
    create_partner,
    create_product,
)


class ReportingPeriodTests(TestCase):
    def test_quarter_end_and_due_date(self):
        period = ReportingPeriod.ensure_for_date(date(2026, 2, 10))
        self.assertEqual(period.name, "2026-Q1")
        self.assertEqual(period.quarter_end, date(2026, 3, 31))
        self.assertEqual(period.due_date, date(2026, 4, 15))

    def test_fourth_quarter_due_date_is_in_next_year(self):
        period = ReportingPeriod.ensure_for_date(date(2026, 12, 10))
        self.assertEqual(period.name, "2026-Q4")
        self.assertEqual(period.quarter_end, date(2026, 12, 31))
        self.assertEqual(period.due_date, date(2027, 1, 15))

    def test_active_period_after_quarter_end(self):
        active = ReportingPeriod.active_for_date(date(2026, 1, 10))
        self.assertEqual(active.name, "2025-Q4")
        self.assertIsNone(ReportingPeriod.active_for_date(date(2026, 1, 16)))


class PortalViewTests(TestCase):
    def setUp(self):
        self.partner = create_partner()
        self.product = create_product()
        self.period = create_open_period()

    def test_login_page_is_available(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Partner-Anmeldung")

    def test_partner_can_submit_stock_report(self):
        self.client.force_login(self.partner.user)
        create_url = reverse("submission_create", args=[self.period.pk])
        self.assertEqual(self.client.get(create_url).status_code, 200)
        response = self.client.post(
            create_url,
            {
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "200",
                "items-0-product": str(self.product.pk),
                "items-0-batch": "A-17",
                "items-0-location": "Hauptlager",
                "items-0-quantity": "12.500",
                "items-0-unit": "",
                "action": "submit",
            },
        )
        submission = Submission.objects.get(partner=self.partner, period=self.period)
        self.assertRedirects(
            response,
            reverse("submission_detail", args=[submission.pk]),
        )
        self.assertEqual(submission.status, Submission.Status.SUBMITTED)
        self.assertIsNotNone(submission.submitted_at)
        item = submission.items.get()
        self.assertEqual(item.quantity, 12.5)
        self.assertEqual(item.unit, "Stück")
        audit = AuditLog.objects.get(submission=submission)
        self.assertEqual(audit.action, AuditLog.Action.SUBMITTED)

    def test_submit_requires_at_least_one_item(self):
        self.client.force_login(self.partner.user)
        response = self.client.post(
            reverse("submission_create", args=[self.period.pk]),
            {
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "0",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "200",
                "items-0-product": "",
                "items-0-batch": "",
                "items-0-location": "",
                "items-0-quantity": "",
                "items-0-unit": "",
                "action": "submit",
            },
        )
        self.assertEqual(response.status_code, 200)
        submission = Submission.objects.get(partner=self.partner, period=self.period)
        self.assertEqual(submission.status, Submission.Status.DRAFT)
        self.assertContains(response, "mindestens eine Position")

    def test_partner_cannot_access_another_partners_submission(self):
        other_partner = create_partner(
            company_name="Anderer Partner",
            email="other@example.com",
        )
        submission = Submission.objects.create(
            partner=other_partner,
            period=self.period,
        )
        self.client.force_login(self.partner.user)
        detail = self.client.get(reverse("submission_detail", args=[submission.pk]))
        edit = self.client.get(reverse("submission_edit", args=[submission.pk]))
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(edit.status_code, 404)

    def test_submitted_report_can_be_corrected_before_deadline(self):
        submission = Submission.objects.create(
            partner=self.partner,
            period=self.period,
            status=Submission.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        item = SubmissionItem.objects.create(
            submission=submission,
            product=self.product,
            quantity=5,
            unit="Stück",
        )
        self.client.force_login(self.partner.user)
        edit_url = reverse("submission_edit", args=[submission.pk])
        self.assertEqual(self.client.get(edit_url).status_code, 200)
        response = self.client.post(
            edit_url,
            {
                "items-TOTAL_FORMS": "1",
                "items-INITIAL_FORMS": "1",
                "items-MIN_NUM_FORMS": "0",
                "items-MAX_NUM_FORMS": "200",
                "items-0-id": str(item.pk),
                "items-0-product": str(self.product.pk),
                "items-0-batch": "",
                "items-0-location": "",
                "items-0-quantity": "7",
                "items-0-unit": "Stück",
                "action": "submit",
            },
        )
        self.assertRedirects(
            response,
            reverse("submission_detail", args=[submission.pk]),
        )
        item.refresh_from_db()
        self.assertEqual(item.quantity, 7)
        audit = AuditLog.objects.get(submission=submission)
        self.assertEqual(audit.action, AuditLog.Action.CORRECTED)

    def test_closed_period_is_read_only(self):
        today = timezone.localdate()
        closed_period = ReportingPeriod.objects.create(
            name="closed",
            quarter_start=today - timedelta(days=90),
            quarter_end=today - timedelta(days=10),
            due_date=today - timedelta(days=1),
        )
        submission = Submission.objects.create(
            partner=self.partner,
            period=closed_period,
            status=Submission.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        self.client.force_login(self.partner.user)
        response = self.client.get(reverse("submission_edit", args=[submission.pk]))
        self.assertEqual(response.status_code, 403)

    def test_submission_is_unique_per_partner_and_period(self):
        Submission.objects.create(partner=self.partner, period=self.period)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Submission.objects.create(partner=self.partner, period=self.period)


class LoginThrottleTests(TestCase):
    def setUp(self):
        reset()
        self.partner = create_partner()

    def tearDown(self):
        reset()

    @override_settings(AXES_FAILURE_LIMIT=3)
    def test_repeated_failures_lock_the_login(self):
        credentials = {
            "username": self.partner.user.username,
            "password": "wrong-password",
        }
        for attempt in range(3):
            response = self.client.post(reverse("login"), credentials)
            expected_status = 429 if attempt == 2 else 200
            self.assertEqual(response.status_code, expected_status)
        response = self.client.post(
            reverse("login"),
            {
                "username": self.partner.user.username,
                "password": "test-password-123",
            },
        )
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Anmeldung vorübergehend gesperrt", status_code=429)
        self.assertNotIn("_auth_user_id", self.client.session)


class ExportTests(TestCase):
    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username="staff@example.com",
            email="staff@example.com",
            password="test-password-123",
            is_staff=True,
        )
        self.partner = create_partner()
        self.period = create_open_period()

    def test_export_requires_staff(self):
        self.client.force_login(self.partner.user)
        response = self.client.get(reverse("staff_export"))
        self.assertEqual(response.status_code, 403)

    def test_staff_is_redirected_from_partner_dashboard(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("dashboard"))
        self.assertRedirects(response, reverse("staff_export"))

    def test_csv_contains_only_submitted_items_and_escapes_formulas(self):
        product = create_product(name="=2+2")
        submission = Submission.objects.create(
            partner=self.partner,
            period=self.period,
            status=Submission.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        SubmissionItem.objects.create(
            submission=submission,
            product=product,
            quantity=5,
            unit="Stück",
        )
        draft_partner = create_partner(
            company_name="Draftpartner",
            email="draft@example.com",
        )
        draft = Submission.objects.create(
            partner=draft_partner,
            period=self.period,
        )
        SubmissionItem.objects.create(
            submission=draft,
            product=create_product(sku="DRAFT-1", name="Nicht exportieren"),
            quantity=9,
            unit="Stück",
        )
        self.client.force_login(self.staff)
        response = self.client.get(
            reverse("staff_export"),
            {"export": "csv", "period": self.period.pk},
        )
        content = response.content.decode("utf-8")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment; filename=", response["Content-Disposition"])
        self.assertTrue(content.startswith("\ufeff"))
        self.assertIn("'=2+2", content)
        self.assertIn("Beispielpartner GmbH", content)
        self.assertNotIn("Draftpartner", content)
        self.assertNotIn("Nicht exportieren", content)
