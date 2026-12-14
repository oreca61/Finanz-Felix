"""
Simulierte Bank-API (ersetzt im Schulprojekt eine echte Bank).

Start:  uvicorn mock_bank:app --port 8001
"""
from fastapi import FastAPI, HTTPException

app = FastAPI(title="Mock-Bank API")

# Erfundene Testkonten: (bank_id, iban) -> Kontodaten
ACCOUNTS = {
    (1, "AT000000000000000001"): {"balance": 1520.50, "currency": "EUR"},
    (2, "AT000000000000000002"): {"balance": 310.00, "currency": "EUR"},
    (3, "AT000000000000000003"): {"balance": 8750.25, "currency": "EUR"},
}


@app.get("/banks/{bank_id}/accounts/{iban}")
def get_account(bank_id: int, iban: str):
    account = ACCOUNTS.get((bank_id, iban))
    if account is None:
        raise HTTPException(404, "Konto bei dieser Bank nicht gefunden.")
    return {"iban": iban, "balance": account["balance"], "currency": account["currency"]}
