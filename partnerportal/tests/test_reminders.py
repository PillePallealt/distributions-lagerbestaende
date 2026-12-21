import os
from datetime import date
from io import StringIO
from unittest.mock import Mock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from partnerportal.emails import GraphEmailService
from partnerportal.models import ReminderLog, ReportingPeriod, Submission
from partnerportal.tests.factories import create_partner


class ReminderCommandTests(TestCase):
    def setUp(self):
        self.partner = create_partner()
        self.period = ReportingPeriod.ensure_for_date(date(2026, 2, 1))

    def run_command(self, on_date, *args):
        with patch(
            "partnerportal.management.commands.send_stock_reminders.timezone.localdate",
            return_value=on_date,
        ):
            call_command(
                "send_stock_reminders",
                *args,
                stdout=StringIO(),
                stderr=StringIO(),
            )

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_seven_day_reminder_is_sent_only_once(self, send_email):
        self.run_command(date(2026, 4, 8))
        self.run_command(date(2026, 4, 8))
        self.assertEqual(send_email.call_count, 1)
        log = ReminderLog.objects.get()
        self.assertEqual(log.kind, ReminderLog.Kind.SEVEN_DAYS)
        self.assertEqual(log.status, ReminderLog.Status.SENT)

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_one_day_reminder_is_sent(self, send_email):
        self.run_command(date(2026, 4, 14))
        self.assertEqual(send_email.call_count, 1)
        log = ReminderLog.objects.get()
        self.assertEqual(log.kind, ReminderLog.Kind.ONE_DAY)

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_submitted_partner_is_not_reminded(self, send_email):
        Submission.objects.create(
            partner=self.partner,
            period=self.period,
            status=Submission.Status.SUBMITTED,
            submitted_at=timezone.now(),
        )
        self.run_command(date(2026, 4, 8))
        send_email.assert_not_called()
        self.assertFalse(ReminderLog.objects.exists())

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_dry_run_sends_no_email_and_writes_no_reminder_log(self, send_email):
        self.run_command(date(2026, 4, 8), "--dry-run")
        send_email.assert_not_called()
        self.assertFalse(ReminderLog.objects.exists())

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_no_reminder_outside_reminder_days(self, send_email):
        self.run_command(date(2026, 4, 9))
        send_email.assert_not_called()
        self.assertFalse(ReminderLog.objects.exists())

    @patch("partnerportal.management.commands.send_stock_reminders.send_reminder_email")
    def test_failed_reminder_can_be_retried(self, send_email):
        send_email.side_effect = [RuntimeError("Mail failed"), None]
        with self.assertRaises(CommandError):
            self.run_command(date(2026, 4, 8))
        log = ReminderLog.objects.get()
        self.assertEqual(log.status, ReminderLog.Status.FAILED)
        self.run_command(date(2026, 4, 8))
        log.refresh_from_db()
        self.assertEqual(log.status, ReminderLog.Status.SENT)
        self.assertEqual(send_email.call_count, 2)


class GraphEmailServiceTests(TestCase):
    @patch("partnerportal.emails.requests.post")
    def test_missing_configuration_fails_before_http(self, post):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(RuntimeError):
            GraphEmailService().send_mail(
                "partner@example.com",
                "Betreff",
                "Text",
            )
        post.assert_not_called()

    @patch("partnerportal.emails.requests.post")
    def test_client_credentials_and_send_mail_request(self, post):
        token_response = Mock()
        token_response.json.return_value = {"access_token": "test-token"}
        token_response.raise_for_status.return_value = None
        send_response = Mock()
        send_response.raise_for_status.return_value = None
        post.side_effect = [token_response, send_response]
        environment = {
            "AZURE_TENANT_ID": "tenant-id",
            "AZURE_CLIENT_ID": "client-id",
            "AZURE_CLIENT_SECRET": "client-secret",
            "MAIL_FROM": "sender@example.com",
        }
        with patch.dict(os.environ, environment, clear=False):
            GraphEmailService().send_mail(
                "partner@example.com",
                "Betreff",
                "Text",
            )
        self.assertEqual(post.call_count, 2)
        token_call = post.call_args_list[0]
        self.assertEqual(
            token_call.args[0],
            "https://login.microsoftonline.com/tenant-id/oauth2/v2.0/token",
        )
        self.assertEqual(token_call.kwargs["data"]["grant_type"], "client_credentials")
        send_call = post.call_args_list[1]
        self.assertEqual(
            send_call.args[0],
            "https://graph.microsoft.com/v1.0/users/sender%40example.com/sendMail",
        )
        self.assertEqual(
            send_call.kwargs["headers"]["Authorization"],
            "Bearer test-token",
        )
        self.assertEqual(
            send_call.kwargs["json"]["message"]["toRecipients"][0]["emailAddress"]["address"],
            "partner@example.com",
        )
