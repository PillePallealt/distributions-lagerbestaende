# Datenbank zur Erfassung von Lagerbeständen von Distributionspartnern

Minimales Python-Beispiel für eine Chat-Vervollständigung mit dem offiziellen Mistral-SDK. Das Beispiel verwendet `mistral-small-latest` und liest den API-Schlüssel aus der Umgebungsvariablen `MISTRAL_API_KEY`.

## Voraussetzungen

- Python 3.10 oder neuer
- Ein Mistral-Konto auf einem Tarif mit API-Zugang

## 1. API-Schlüssel in Studio erstellen

1. Öffne [Mistral Studio](https://console.mistral.ai) und wechsle zu [API Keys](https://console.mistral.ai/api-keys).
2. Wähle **New key** und vergib einen Namen sowie ein Ablaufdatum.
3. Wähle den gewünschten Connector-Zugriff und erstelle den Schlüssel.
4. Kopiere den Schlüssel sofort und speichere ihn sicher. Aus Sicherheitsgründen wird er nur einmal vollständig angezeigt und darf nicht ins Repository übernommen werden.

Die ausführliche Anleitung findest du im [Mistral-Doku-Quickstart zur API-Schlüsselerstellung](https://docs.mistral.ai/getting-started/quickstarts/studio/activate-and-generate-api-key).

## 2. SDK installieren

Öffne ein Terminal im Projektordner und führe unter Linux oder macOS aus:

```bash
cd distributions-lagerbestaende
python3 -m pip install "mistralai>=2"
```

## 3. API-Schlüssel im Terminal setzen

Ersetze den Platzhalter durch deinen eigenen Schlüssel:

```bash
export MISTRAL_API_KEY="dein-api-schluessel"
```

Die Variable gilt nur für die aktuelle Terminal-Sitzung. Unter Windows PowerShell verwendest du stattdessen:

```powershell
$env:MISTRAL_API_KEY="dein-api-schluessel"
```

## 4. Beispiel ausführen

Führe im Projektordner aus:

```bash
python3 main.py
```

Unter Windows PowerShell lautet der Befehl `python main.py`. Das Programm sendet eine Anfrage an `mistral-small-latest` und gibt die Antwort des Modells im Terminal aus.

Weitere Informationen: [Mistral-Dokumentation zu Chat-Vervollständigungen](https://docs.mistral.ai/inference/conversations/chat-completion).
