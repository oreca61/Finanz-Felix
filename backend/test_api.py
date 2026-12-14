"""
Tests für das Backend.

Start:  pytest
"""
import os
import tempfile
from datetime import date

# Eigene Test-Datenbank, damit die echte nicht verändert wird
os.environ["FINANZ_DB"] = os.path.join(tempfile.mkdtemp(), "test.db")

import httpx
import pytest
from fastapi.testclient import TestClient

import bank_client
import database
import main
import mock_bank

IBAN = "AT000000000000000001"


@pytest.fixture
def api(monkeypatch):
    # Jeder Test startet mit leerer Datenbank
    if os.path.exists(database.DB_PATH):
        os.remove(database.DB_PATH)
    # Statt eines echten Servers wird die Mock-Bank direkt verwendet
    monkeypatch.setattr(bank_client, "client", TestClient(mock_bank.app))
    with TestClient(main.app) as client:
        yield client


def new_account(api, iban=IBAN, bank_id=1):
    return api.post("/accounts", json={"customer_name": "Test", "bank_id": bank_id, "iban": iban})


def use_fake_bank(monkeypatch, handler):
    fake = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://bank")
    monkeypatch.setattr(bank_client, "client", fake)


def test_account_create_read_sync_delete(api):
    created = new_account(api)
    assert created.status_code == 201
    assert created.json()["balance"] == 1520.50

    account_id = created.json()["id"]
    assert api.get(f"/accounts/{account_id}").json()["iban"] == IBAN
    assert len(api.get("/accounts").json()) == 1
    assert api.post(f"/accounts/{account_id}/sync").status_code == 200
    assert api.delete(f"/accounts/{account_id}").status_code == 204
    assert api.get(f"/accounts/{account_id}").status_code == 404


def test_account_errors(api):
    assert new_account(api, bank_id=999).status_code == 404
    assert new_account(api, iban="AT000000000000000099").status_code == 404
    assert new_account(api, iban="abc").status_code == 422
    new_account(api)
    assert new_account(api).status_code == 409


def test_bank_unreachable(api, monkeypatch):
    def handler(request):
        raise httpx.ConnectError("aus")

    use_fake_bank(monkeypatch, handler)
    assert new_account(api).status_code == 503


def test_bank_timeout(api, monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout("zu langsam")

    use_fake_bank(monkeypatch, handler)
    assert new_account(api).status_code == 504


@pytest.mark.parametrize("response", [
    httpx.Response(500),
    httpx.Response(200, text="kein json"),
    httpx.Response(200, json={"falsch": 1}),
])
def test_bank_bad_response(api, monkeypatch, response):
    use_fake_bank(monkeypatch, lambda request: response)
    assert new_account(api).status_code == 502


def test_transactions_and_summary(api):
    data = {"name": "Kaffee", "amount": 2.5, "type": "expense", "payment_method": "card"}
    created = api.post("/transactions", json=data)
    assert created.status_code == 201
    assert len(api.get("/transactions").json()) == 1
    assert api.get("/summary").json()["expense"] == 2.5
    assert api.get("/warning").status_code == 200
    assert api.get("/trend").status_code == 200
    assert api.post("/simulate", json={"cost": 100}).status_code == 200
    assert api.delete(f"/transactions/{created.json()['id']}").status_code == 204


def test_savings_goal(api):
    assert api.post("/savings-goal/deposit", json={"amount": 5}).status_code == 400
    api.put("/savings-goal", json={"title": "Urlaub", "target_amount": 100})
    assert api.post("/savings-goal/deposit", json={"amount": 25}).json()["percentage"] == 25
    assert api.post("/savings-goal/reset").json()["current_amount"] == 0
    assert api.delete("/savings-goal").status_code == 204
    assert api.get("/savings-goal").json()["defined"] is False


def test_contracts(api):
    data = {"name": "Netflix", "amount": 10, "next_due": date.today().isoformat()}
    contract_id = api.post("/contracts", json=data).json()["id"]
    assert len(api.get("/contracts").json()) == 1
    assert len(api.get("/contracts/reminders").json()) == 1
    assert api.get("/contracts/detect").status_code == 200
    assert api.patch(f"/contracts/{contract_id}", json={"amount": 12}).json()["amount"] == 12
    assert api.post(f"/contracts/{contract_id}/renew").status_code == 200
    assert api.patch(f"/contracts/{contract_id}", json={"next_due": None}).status_code == 422
    assert api.delete(f"/contracts/{contract_id}").status_code == 204


def test_debts(api):
    debt_id = api.post("/debts", json={"name": "Auto", "total_amount": 100}).json()["id"]
    assert len(api.get("/debts").json()) == 1
    assert api.patch(f"/debts/{debt_id}", json={"remaining_amount": 50}).status_code == 200
    assert api.patch(f"/debts/{debt_id}", json={"remaining_amount": None}).status_code == 422
    assert api.delete(f"/debts/{debt_id}").status_code == 204


def test_banks_and_reviews(api):
    bank = api.post("/banks", json={"name": "Testbank"})
    assert bank.status_code == 201
    assert api.post("/banks", json={"name": "Testbank"}).status_code == 409
    assert api.get("/banks").status_code == 200
    assert api.get("/banks/1").status_code == 200
    assert len(api.get("/banks/compare?ids=1,2").json()) == 2
    review = {"rating": 5, "friendliness": 4}
    assert api.post("/banks/1/reviews", json=review).status_code == 201
    assert len(api.get("/banks/1/reviews").json()) == 1


def test_invalid_input_message(api):
    response = api.post("/transactions", json={"name": "x", "amount": -1, "type": "expense"})
    assert response.status_code == 422
    assert "amount" in response.json()["detail"]

    # 0.001 wird auf 0 gerundet und von der Datenbank abgelehnt
    response = api.post("/transactions", json={"name": "x", "amount": 0.001, "type": "expense"})
    assert response.status_code == 400
