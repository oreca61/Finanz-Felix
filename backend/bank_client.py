"""REST-Verbindung zur Bank-API inklusive Fehlerbehandlung."""
import os

import httpx
from fastapi import HTTPException

BANK_API_URL = os.environ.get("BANK_API_URL", "http://127.0.0.1:8001")

client = httpx.Client(base_url=BANK_API_URL, timeout=5.0)


def fetch_account(bank_id: int, iban: str) -> dict:
    """Holt Kontostand und Währung eines Kontos von der Bank."""
    try:
        response = client.get(f"/banks/{bank_id}/accounts/{iban}")
    except httpx.TimeoutException:
        raise HTTPException(504, "Die Bank antwortet nicht (Zeitüberschreitung).")
    except httpx.RequestError:
        raise HTTPException(503, "Die Bank ist derzeit nicht erreichbar.")

    if response.status_code == 404:
        raise HTTPException(404, "Konto bei dieser Bank nicht gefunden.")
    if response.status_code != 200:
        raise HTTPException(502, "Die Bank hat einen Fehler gemeldet.")

    try:
        data = response.json()
        return {"balance": float(data["balance"]), "currency": str(data["currency"])}
    except (ValueError, KeyError, TypeError):
        raise HTTPException(502, "Die Bank hat eine ungültige Antwort geliefert.")
