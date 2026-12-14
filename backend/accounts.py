"""Endpunkte für Kundenkonten."""
from fastapi import APIRouter, Depends, HTTPException

import bank_client
import schemas
from database import get_db

router = APIRouter(prefix="/accounts", tags=["Kundenkonten"])


def _find_account(db, account_id: int):
    row = db.execute("SELECT * FROM customer_accounts WHERE id = ?", (account_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Kundenkonto nicht gefunden.")
    return row


@router.get("")
def list_accounts(db=Depends(get_db)):
    rows = db.execute("SELECT * FROM customer_accounts ORDER BY id").fetchall()
    return [dict(r) for r in rows]


@router.get("/{account_id}")
def get_account(account_id: int, db=Depends(get_db)):
    return dict(_find_account(db, account_id))


@router.post("", status_code=201)
def create_account(data: schemas.AccountCreate, db=Depends(get_db)):
    """Prüft das Konto bei der Bank und speichert es in der Datenbank."""
    if db.execute("SELECT 1 FROM banks WHERE id = ?", (data.bank_id,)).fetchone() is None:
        raise HTTPException(404, "Bank nicht gefunden.")
    if db.execute("SELECT 1 FROM customer_accounts WHERE iban = ?", (data.iban,)).fetchone():
        raise HTTPException(409, "Dieses Konto ist bereits gespeichert.")

    bank_data = bank_client.fetch_account(data.bank_id, data.iban)
    cur = db.execute(
        "INSERT INTO customer_accounts (customer_name, bank_id, iban, balance, currency) "
        "VALUES (?, ?, ?, ?, ?)",
        (data.customer_name, data.bank_id, data.iban, bank_data["balance"], bank_data["currency"]),
    )
    db.commit()
    return dict(_find_account(db, cur.lastrowid))


@router.post("/{account_id}/sync")
def sync_account(account_id: int, db=Depends(get_db)):
    """Aktualisiert den Kontostand über die Bank-API."""
    account = _find_account(db, account_id)
    bank_data = bank_client.fetch_account(account["bank_id"], account["iban"])
    db.execute(
        "UPDATE customer_accounts SET balance = ?, currency = ?, "
        "synced_at = CURRENT_TIMESTAMP WHERE id = ?",
        (bank_data["balance"], bank_data["currency"], account_id),
    )
    db.commit()
    return dict(_find_account(db, account_id))


@router.delete("/{account_id}", status_code=204)
def delete_account(account_id: int, db=Depends(get_db)):
    _find_account(db, account_id)
    db.execute("DELETE FROM customer_accounts WHERE id = ?", (account_id,))
    db.commit()
