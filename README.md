# Cathejell-Lagerstände für Distributionspartner

Eigenständige Django-Web-Anwendung für die quartalsweise Erfassung von Cathejell-Lagerbeständen. Die Anwendung läuft auf Montavit-eigener Infrastruktur und benötigt kein Mistral-Konto und keine Mistral-Plattform.

## Funktionen

- Individuelle Partner-Logins ohne Selbstregistrierung; Partner sehen nur ihre eigenen Meldungen.
- Lagerstandspositionen mit Produkt, optionaler Charge, Lagerort, Menge, Einheit und Quartalsstichtag.
- Entwürfe und verbindliche Einreichung; Korrekturen sind bis zur Abgabefrist möglich.
- Automatische Quartalszeiträume mit Abgabe am 15. Januar, April, Juli und Oktober für das vorherige Quartal.
- Microsoft-365-Erinnerungen 7 und 1 Tag vor der Frist, nur für Partner ohne eingereichte Meldung.
- Geschützter CSV-Export für Montavit-Mitarbeiter, filterbar nach Quartal und Partner.
- Login-Drosselung nach fünf Fehlversuchen, rollenbasierte Zugriffe und Änderungsprotokolle für Meldungen.

## Voraussetzungen

- Python 3.12 oder neuer
- [uv](https://docs.astral.sh/uv/)
- Docker mit Docker Compose für die lokale PostgreSQL-Datenbank
- Für produktive Erinnerungen: Microsoft Entra ID und ein Postfach in Microsoft 365

## Lokal starten

Im Projektordner ausführen:

```bash
cd distributions-lagerbestaende
cp .env.example .env
```

Danach `.env` anpassen, insbesondere `SECRET_KEY` und `DB_PASSWORD`. Anschließend:

```bash
set -a
source .env
set +a
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt
source .venv/bin/activate
docker compose up -d
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Die Anwendung ist dann unter `http://127.0.0.1:8000` erreichbar. Docker Compose veröffentlicht PostgreSQL nur auf `127.0.0.1`.

## Partner und Produkte einrichten

1. Unter `http://127.0.0.1:8000/admin/` mit dem Superuser-Konto anmelden.
2. Für jeden Partner einen Django-Benutzer anlegen. Als Benutzername wird dieselbe E-Mail-Adresse verwendet, mit der sich der Partner anmeldet.
3. Ein **Partner**-Profil mit Unternehmen, Ansprechpartner, E-Mail-Adresse und verknüpften Benutzerkonto anlegen.
4. Unter **Produkte** die Cathejell-Varianten mit SKU und Mengeneinheit pflegen.
5. Die Quartalszeiträume werden beim Öffnen des Dashboards und beim Erinnerungslauf automatisch angelegt und können in der Administration kontrolliert werden.

Partner melden sich unter `/accounts/login/` an. Montavit-Mitarbeiter mit Staff-Status verwenden `/staff/export/` für Vorschau und CSV-Export.

## Microsoft 365 einrichten

1. In Microsoft Entra ID eine App-Registrierung erstellen.
2. Die **Anwendungsberechtigung** `Mail.Send` für Microsoft Graph erteilen und durch einen Administrator bestätigen lassen.
3. Ein Absenderpostfach festlegen, das die App-Nachrichten senden darf.
4. Die folgenden Werte als Umgebungsvariablen beziehungsweise in der produktiven Secret-Verwaltung hinterlegen:

```bash
AZURE_TENANT_ID="..."
AZURE_CLIENT_ID="..."
AZURE_CLIENT_SECRET="..."
MAIL_FROM="lagerbestaende@montavit.example"
APP_BASE_URL="https://lagerbestaende.montavit.example"
```

Niemals echte Zugangsdaten in Git committen oder in die Dokumentation kopieren.

## Erinnerungen prüfen und planen

Zuerst ohne E-Mail-Versand prüfen:

```bash
python manage.py send_stock_reminders --dry-run
```

Erst nach Freigabe und mit produktiver Microsoft-365-Konfiguration senden:

```bash
python manage.py send_stock_reminders
```

Diesen Befehl täglich um 06:00 Uhr in `Europe/Vienna` durch cron oder einen systemd-Timer ausführen. Erfolgreiche Erinnerungen werden in `ReminderLog` festgehalten und nicht erneut gesendet; fehlgeschlagene Versandversuche können beim nächsten Lauf wiederholt werden. Der Timer muss täglich laufen, da einzelne verpasste Erinnerungstermine nicht automatisch nachgeholt werden.

## Tests und Checks

Die Tests verwenden SQLite und versenden keine echten E-Mails:

```bash
DB_ENGINE=django.db.backends.sqlite3 DB_NAME=':memory:' python manage.py test partnerportal.tests -v 2
DB_ENGINE=django.db.backends.sqlite3 DB_NAME=':memory:' python manage.py check
DB_ENGINE=django.db.backends.sqlite3 DB_NAME=':memory:' python manage.py makemigrations --check --dry-run
```

Geprüft werden unter anderem Quartalsfristen, Partner-Trennung, Einreichung und Korrektur, Login-Drosselung, Erinnerungslogik und Wiederholungen, Microsoft-Graph-Anfragen sowie CSV-Inhalt und Formel-Escape-Schutz.

## Produktivbetrieb

- `DEBUG=False` und `PRODUCTION=True` setzen.
- Einen langen zufälligen `SECRET_KEY`, passende `ALLOWED_HOSTS` und `CSRF_TRUSTED_ORIGINS` konfigurieren.
- HTTPS über den montavit-eigenen Reverse Proxy bereitstellen und anschließend `python manage.py check --deploy` ausführen.
- PostgreSQL-Backups, Monitoring und die Aktualisierung von Betriebssystem und Abhängigkeiten einplanen.
- Vor dem Produktivstart die Datenschutz- und Hosting-Freigabe der Montavit-IT einholen.

Diese Lieferung enthält Anwendung, Migrationen, Tests und Dokumentation, aber kein Deployment und keine produktiven E-Mails.
