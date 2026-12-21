from datetime import date, timedelta

import requests
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from partnerportal.emails import send_reminder_email
from partnerportal.models import Partner, ReminderLog, ReportingPeriod, Submission


class Command(BaseCommand):
    help = "Sendet quartalsweise Lagerstand-Erinnerungen über Microsoft Graph."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Zeigt notwendige Erinnerungen an, ohne E-Mails zu senden oder Logs zu schreiben.",
        )

    def handle(self, *args, **options):
        today = timezone.localdate()
        current_quarter_month = ((today.month - 1) // 3) * 3 + 1
        current_quarter_start = date(today.year, current_quarter_month, 1)
        ReportingPeriod.ensure_for_date(today)
        ReportingPeriod.ensure_for_date(current_quarter_start - timedelta(days=1))

        dry_run = options["dry_run"]
        partners = list(
            Partner.objects.filter(active=True, user__is_active=True).select_related(
                "user"
            )
        )
        kind_by_days = {
            7: ReminderLog.Kind.SEVEN_DAYS,
            1: ReminderLog.Kind.ONE_DAY,
        }
        sent_count = 0
        failure_count = 0

        for period in ReportingPeriod.objects.all():
            days_remaining = (period.due_date - today).days
            kind = kind_by_days.get(days_remaining)
            if not kind:
                continue
            submitted_partner_ids = set(
                Submission.objects.filter(
                    period=period,
                    status=Submission.Status.SUBMITTED,
                ).values_list("partner_id", flat=True)
            )
            for partner in partners:
                if partner.id in submitted_partner_ids:
                    continue
                existing = ReminderLog.objects.filter(
                    partner=partner,
                    period=period,
                    kind=kind,
                ).first()
                if existing and existing.status == ReminderLog.Status.SENT:
                    continue
                if dry_run:
                    self.stdout.write(
                        f"Erinnerung für {partner.company_name} <{partner.contact_email}> "
                        f"zu {period.name} ({days_remaining} Tag(e))."
                    )
                    continue

                log, _ = ReminderLog.objects.get_or_create(
                    partner=partner,
                    period=period,
                    kind=kind,
                    defaults={
                        "recipient": partner.contact_email,
                        "status": ReminderLog.Status.PENDING,
                    },
                )
                if log.status == ReminderLog.Status.SENT:
                    continue
                log.status = ReminderLog.Status.PENDING
                log.recipient = partner.contact_email
                log.error = ""
                log.save(update_fields=["status", "recipient", "error", "updated_at"])
                try:
                    send_reminder_email(
                        recipient=partner.contact_email,
                        company_name=partner.company_name,
                        period=period,
                        days_remaining=days_remaining,
                    )
                except (RuntimeError, KeyError, requests.RequestException) as exc:
                    log.status = ReminderLog.Status.FAILED
                    log.error = str(exc)[:2000]
                    log.save(update_fields=["status", "error", "updated_at"])
                    failure_count += 1
                    self.stderr.write(
                        f"Erinnerung für {partner.company_name} fehlgeschlagen: {exc}"
                    )
                else:
                    log.status = ReminderLog.Status.SENT
                    log.sent_at = timezone.now()
                    log.save(
                        update_fields=["status", "sent_at", "updated_at"]
                    )
                    sent_count += 1

        if failure_count:
            raise CommandError(
                f"{failure_count} Erinnerung(en) fehlgeschlagen; "
                f"{sent_count} erfolgreich gesendet."
            )
        if dry_run:
            self.stdout.write(self.style.SUCCESS("Dry-run abgeschlossen."))
        else:
            self.stdout.write(
                self.style.SUCCESS(f"{sent_count} Erinnerung(en) gesendet.")
            )
