import os
from urllib.parse import quote

import requests
from django.conf import settings


class GraphEmailService:
    def __init__(self):
        self.tenant_id = os.environ.get("AZURE_TENANT_ID", "")
        self.client_id = os.environ.get("AZURE_CLIENT_ID", "")
        self.client_secret = os.environ.get("AZURE_CLIENT_SECRET", "")
        self.sender = os.environ.get("MAIL_FROM", "")

    def access_token(self):
        values = {
            "AZURE_TENANT_ID": self.tenant_id,
            "AZURE_CLIENT_ID": self.client_id,
            "AZURE_CLIENT_SECRET": self.client_secret,
            "MAIL_FROM": self.sender,
        }
        missing = [name for name, value in values.items() if not value]
        if missing:
            raise RuntimeError(
                "Fehlende Umgebungsvariablen: " + ", ".join(missing)
            )
        response = requests.post(
            f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token",
            data={
                "grant_type": "client_credentials",
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "scope": "https://graph.microsoft.com/.default",
            },
            timeout=30,
        )
        response.raise_for_status()
        return response.json()["access_token"]

    def send_mail(self, recipient, subject, body):
        token = self.access_token()
        response = requests.post(
            f"https://graph.microsoft.com/v1.0/users/{quote(self.sender, safe='')}/sendMail",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "message": {
                    "subject": subject,
                    "body": {"contentType": "Text", "content": body},
                    "toRecipients": [
                        {"emailAddress": {"address": recipient}}
                    ],
                },
                "saveToSentItems": True,
            },
            timeout=30,
        )
        response.raise_for_status()


def send_reminder_email(recipient, company_name, period, days_remaining):
    due_date = period.due_date.strftime("%d.%m.%Y")
    app_url = settings.APP_BASE_URL.rstrip("/")
    subject = f"Erinnerung: Cathejell-Lagerstände für {period.name}"
    body = (
        "Sehr geehrte Damen und Herren,\n\n"
        f"für {company_name} fehlt noch die Cathejell-Lagerstandsmeldung "
        f"für {period.name}.\n"
        f"Bitte reichen Sie die Meldung bis {due_date} über {app_url} ein.\n"
        f"Die Abgabefrist endet in {days_remaining} Tag(en).\n\n"
        "Freundliche Grüße\nMontavit Produktionsplanung"
    )
    GraphEmailService().send_mail(recipient, subject, body)
