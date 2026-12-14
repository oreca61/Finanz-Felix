"""
Finanz Felix – Backend (FastAPI + SQLite)

Start:  uvicorn main:app --reload      (im Ordner backend/)
Docs:   http://127.0.0.1:8000/docs
"""
import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

import accounts
import errors
import schemas
import services
from database import get_db, init_db
import uvicorn


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Finanz Felix API", version="1.0", lifespan=lifespan)

# Das Frontend wird als statische Datei geöffnet -> CORS offen (nur für Entwicklung!)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Kundenkonten und verständliche Fehlermeldungen
app.include_router(accounts.router)
app.add_exception_handler(RequestValidationError, errors.validation_error)
app.add_exception_handler(sqlite3.IntegrityError, errors.database_error)


# =====================================================================
# REQ-01: Buchungen (Einnahmen / Ausgaben)
# =====================================================================

@app.get("/transactions")
def list_transactions(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    type: Optional[Literal["income", "expense"]] = None,
    limit: int = Query(default=50, ge=1, le=500),
    db=Depends(get_db),
):
    sql = "SELECT * FROM transactions WHERE 1 = 1"
    params = []
    if month:
        sql += " AND substr(booking_date, 1, 7) = ?"
        params.append(month)
    if type:
        sql += " AND type = ?"
        params.append(type)
    sql += " ORDER BY booking_date DESC, id DESC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in db.execute(sql, params).fetchall()]


@app.post("/transactions", status_code=201)
def create_transaction(data: schemas.TransactionCreate, db=Depends(get_db)):
    booking_date = (data.booking_date or date.today()).isoformat()

    # Auto-Save: bei Kartenzahlung auf den nächsten Euro aufrunden
    round_up = 0.0
    if data.type == "expense" and data.payment_method == "card":
        cents = round(data.amount * 100)
        round_up = ((-cents) % 100) / 100

    cur = db.execute(
        "INSERT INTO transactions "
        "(name, amount, type, category, account, booking_date, is_fixed, payment_method, round_up) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)",
        (
            data.name,
            round(data.amount, 2),
            data.type,
            data.category,
            data.account,
            booking_date,
            int(data.is_fixed),
            data.payment_method,
        ),
    )
    tx_id = cur.lastrowid

    # Aufrundungsbetrag nur buchen, wenn ein Sparziel existiert und noch Platz ist
    if round_up > 0:
        goal = db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone()
        if goal["target_amount"] > 0 and goal["current_amount"] < goal["target_amount"]:
            applied = min(round_up, goal["target_amount"] - goal["current_amount"])
            db.execute(
                "UPDATE savings_goal SET current_amount = current_amount + ? WHERE id = 1",
                (applied,),
            )
            db.execute("UPDATE transactions SET round_up = ? WHERE id = ?", (applied, tx_id))

    db.commit()
    return dict(db.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone())


@app.delete("/transactions/{tx_id}", status_code=204)
def delete_transaction(tx_id: int, db=Depends(get_db)):
    tx = db.execute("SELECT * FROM transactions WHERE id = ?", (tx_id,)).fetchone()
    if tx is None:
        raise HTTPException(404, "Buchung nicht gefunden.")

    # Aufrundungsbetrag wieder vom Sparziel abziehen
    if tx["round_up"] > 0:
        db.execute(
            "UPDATE savings_goal SET current_amount = MAX(0, current_amount - ?) WHERE id = 1",
            (tx["round_up"],),
        )
    db.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
    db.commit()


@app.get("/summary")
def get_summary(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db=Depends(get_db),
):
    """Alle Werte für die vier KPI-Karten + Auto-Save-Anzeige."""
    return services.build_summary(db, month or services.current_month())


# =====================================================================
# REQ-03: Frühwarnsystem
# =====================================================================

@app.get("/warning")
def get_warning(db=Depends(get_db)):
    return services.build_warning(db)


# =====================================================================
# REQ-04: Sparziel
# =====================================================================

def _goal_response(row) -> dict:
    target = row["target_amount"]
    current = row["current_amount"]
    percentage = min(100, round(current / target * 100)) if target > 0 else 0
    return {
        "title": row["title"],
        "target_amount": target,
        "current_amount": round(current, 2),
        "target_date": row["target_date"],
        "percentage": percentage,
        "remaining": round(max(0, target - current), 2),
        "defined": target > 0,
        "reached": target > 0 and current >= target,
    }


@app.get("/savings-goal")
def get_savings_goal(db=Depends(get_db)):
    return _goal_response(db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone())


@app.put("/savings-goal")
def set_savings_goal(data: schemas.SavingsGoalSet, db=Depends(get_db)):
    """Legt das Sparziel an bzw. ändert es. Bereits gespartes Geld bleibt erhalten."""
    db.execute(
        "UPDATE savings_goal SET title = ?, target_amount = ?, target_date = ?, "
        "current_amount = MIN(current_amount, ?) WHERE id = 1",
        (
            data.title,
            data.target_amount,
            data.target_date.isoformat() if data.target_date else None,
            data.target_amount,
        ),
    )
    db.commit()
    return _goal_response(db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone())


@app.delete("/savings-goal", status_code=204)
def delete_savings_goal(db=Depends(get_db)):
    db.execute(
        "UPDATE savings_goal SET title = NULL, target_amount = 0, "
        "current_amount = 0, target_date = NULL WHERE id = 1"
    )
    db.commit()


@app.post("/savings-goal/deposit")
def deposit_savings(data: schemas.Deposit, db=Depends(get_db)):
    goal = db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone()
    if goal["target_amount"] <= 0:
        raise HTTPException(400, "Bitte erst ein Sparziel definieren.")

    new_amount = min(goal["target_amount"], goal["current_amount"] + data.amount)
    db.execute("UPDATE savings_goal SET current_amount = ? WHERE id = 1", (new_amount,))
    db.commit()
    return _goal_response(db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone())


@app.post("/savings-goal/reset")
def reset_savings(db=Depends(get_db)):
    db.execute("UPDATE savings_goal SET current_amount = 0 WHERE id = 1")
    db.commit()
    return _goal_response(db.execute("SELECT * FROM savings_goal WHERE id = 1").fetchone())


# =====================================================================
# REQ-05: Monatsvergleich / Trend
# =====================================================================

@app.get("/trend")
def get_trend(months: int = Query(default=6, ge=2, le=24), db=Depends(get_db)):
    return services.build_trend(db, months)


# =====================================================================
# REQ-06: Verträge & Vertragserkennung
# =====================================================================

def _contract_row(row) -> dict:
    d = dict(row)
    d["active"] = bool(d["active"])
    d["days_until_due"] = (date.fromisoformat(d["next_due"]) - date.today()).days
    d["reminder_active"] = d["active"] and d["days_until_due"] <= d["notice_days"]
    return d


@app.get("/contracts")
def list_contracts(db=Depends(get_db)):
    rows = db.execute("SELECT * FROM contracts ORDER BY next_due").fetchall()
    return [_contract_row(r) for r in rows]


@app.get("/contracts/reminders")
def contract_reminders(db=Depends(get_db)):
    """Verträge, bei denen die Erinnerungsfrist (notice_days) erreicht ist."""
    rows = db.execute("SELECT * FROM contracts WHERE active = 1 ORDER BY next_due").fetchall()
    return [c for c in (_contract_row(r) for r in rows) if c["reminder_active"]]


@app.get("/contracts/detect")
def detect_contracts(db=Depends(get_db)):
    """Vorschläge aus wiederkehrenden Buchungen (noch nicht gespeichert)."""
    return services.detect_contracts(db)


@app.post("/contracts", status_code=201)
def create_contract(data: schemas.ContractCreate, db=Depends(get_db)):
    cur = db.execute(
        "INSERT INTO contracts (name, amount, interval, next_due, notice_days) "
        "VALUES (?, ?, ?, ?, ?)",
        (data.name, data.amount, data.interval, data.next_due.isoformat(), data.notice_days),
    )
    db.commit()
    row = db.execute("SELECT * FROM contracts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _contract_row(row)


@app.patch("/contracts/{contract_id}")
def update_contract(contract_id: int, data: schemas.ContractUpdate, db=Depends(get_db)):
    if db.execute("SELECT 1 FROM contracts WHERE id = ?", (contract_id,)).fetchone() is None:
        raise HTTPException(404, "Vertrag nicht gefunden.")

    fields = data.model_dump(exclude_unset=True)
    if "next_due" in fields:
        fields["next_due"] = fields["next_due"].isoformat()
    if "active" in fields:
        fields["active"] = int(fields["active"])

    if fields:
        set_clause = ", ".join(f"{col} = ?" for col in fields)  # Spaltennamen aus dem Schema
        db.execute(
            f"UPDATE contracts SET {set_clause} WHERE id = ?",
            (*fields.values(), contract_id),
        )
        db.commit()
    row = db.execute("SELECT * FROM contracts WHERE id = ?", (contract_id,)).fetchone()
    return _contract_row(row)


@app.post("/contracts/{contract_id}/renew")
def renew_contract(contract_id: int, db=Depends(get_db)):
    """Setzt das Fälligkeitsdatum um ein Intervall weiter (nach Abbuchung)."""
    row = db.execute("SELECT * FROM contracts WHERE id = ?", (contract_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Vertrag nicht gefunden.")
    new_due = services.next_due_after(date.fromisoformat(row["next_due"]), row["interval"])
    db.execute("UPDATE contracts SET next_due = ? WHERE id = ?", (new_due.isoformat(), contract_id))
    db.commit()
    row = db.execute("SELECT * FROM contracts WHERE id = ?", (contract_id,)).fetchone()
    return _contract_row(row)


@app.delete("/contracts/{contract_id}", status_code=204)
def delete_contract(contract_id: int, db=Depends(get_db)):
    cur = db.execute("DELETE FROM contracts WHERE id = ?", (contract_id,))
    db.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Vertrag nicht gefunden.")


# =====================================================================
# Schulden
# =====================================================================

@app.get("/debts")
def list_debts(db=Depends(get_db)):
    return [dict(r) for r in db.execute("SELECT * FROM debts ORDER BY id").fetchall()]


@app.post("/debts", status_code=201)
def create_debt(data: schemas.DebtCreate, db=Depends(get_db)):
    remaining = data.total_amount if data.remaining_amount is None else data.remaining_amount
    if remaining > data.total_amount:
        raise HTTPException(422, "Restschuld darf nicht größer als die Gesamtschuld sein.")
    cur = db.execute(
        "INSERT INTO debts (name, total_amount, remaining_amount, monthly_rate, interest_rate) "
        "VALUES (?, ?, ?, ?, ?)",
        (data.name, data.total_amount, remaining, data.monthly_rate, data.interest_rate),
    )
    db.commit()
    return dict(db.execute("SELECT * FROM debts WHERE id = ?", (cur.lastrowid,)).fetchone())


@app.patch("/debts/{debt_id}")
def update_debt(debt_id: int, data: schemas.DebtUpdate, db=Depends(get_db)):
    row = db.execute("SELECT * FROM debts WHERE id = ?", (debt_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Schuld nicht gefunden.")

    fields = data.model_dump(exclude_unset=True)
    if fields.get("remaining_amount", 0) > row["total_amount"]:
        raise HTTPException(422, "Restschuld darf nicht größer als die Gesamtschuld sein.")

    if fields:
        set_clause = ", ".join(f"{col} = ?" for col in fields)
        db.execute(
            f"UPDATE debts SET {set_clause} WHERE id = ?",
            (*fields.values(), debt_id),
        )
        db.commit()
    return dict(db.execute("SELECT * FROM debts WHERE id = ?", (debt_id,)).fetchone())


@app.delete("/debts/{debt_id}", status_code=204)
def delete_debt(debt_id: int, db=Depends(get_db)):
    cur = db.execute("DELETE FROM debts WHERE id = ?", (debt_id,))
    db.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "Schuld nicht gefunden.")


# =====================================================================
# REQ-02 / REQ-12: Banken-Vergleich & Bewertungen
# =====================================================================

BANK_SELECT = """
    SELECT b.id, b.name, b.description, b.monthly_fee, b.interest_rate,
           COUNT(r.id)                      AS review_count,
           ROUND(AVG(r.rating), 1)          AS avg_rating,
           ROUND(AVG(r.friendliness), 1)    AS avg_friendliness
    FROM banks b
    LEFT JOIN bank_reviews r ON r.bank_id = b.id
"""


@app.get("/banks")
def list_banks(
    search: str = "",
    sort: Literal["rating", "friendliness"] = "rating",
    db=Depends(get_db),
):
    # sort ist per Literal auf zwei feste Werte begrenzt -> sicher für f-String
    sort_column = "avg_rating" if sort == "rating" else "avg_friendliness"
    sql = (
        BANK_SELECT
        + " WHERE b.name LIKE ? GROUP BY b.id"
        + f" ORDER BY {sort_column} IS NULL, {sort_column} DESC, b.name"
    )
    return [dict(r) for r in db.execute(sql, (f"%{search}%",)).fetchall()]


@app.get("/banks/compare")
def compare_banks(
    ids: str = Query(description="Kommagetrennte Bank-IDs, z. B. 1,2,3"),
    db=Depends(get_db),
):
    try:
        id_list = [int(x) for x in ids.split(",") if x.strip()]
    except ValueError:
        raise HTTPException(422, "ids muss eine Liste von Zahlen sein.")
    if not 2 <= len(id_list) <= 3:
        raise HTTPException(422, "Bitte 2 oder 3 Banken zum Vergleichen angeben.")

    placeholders = ",".join("?" for _ in id_list)
    sql = BANK_SELECT + f" WHERE b.id IN ({placeholders}) GROUP BY b.id"
    return [dict(r) for r in db.execute(sql, id_list).fetchall()]


@app.post("/banks", status_code=201)
def create_bank(data: schemas.BankCreate, db=Depends(get_db)):
    if db.execute("SELECT 1 FROM banks WHERE name = ?", (data.name,)).fetchone():
        raise HTTPException(409, "Diese Bank existiert bereits.")
    cur = db.execute(
        "INSERT INTO banks (name, description, monthly_fee, interest_rate) VALUES (?, ?, ?, ?)",
        (data.name, data.description, data.monthly_fee, data.interest_rate),
    )
    db.commit()
    return dict(db.execute(BANK_SELECT + " WHERE b.id = ? GROUP BY b.id", (cur.lastrowid,)).fetchone())


@app.get("/banks/{bank_id}")
def get_bank(bank_id: int, db=Depends(get_db)):
    row = db.execute(BANK_SELECT + " WHERE b.id = ? GROUP BY b.id", (bank_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Bank nicht gefunden.")
    return dict(row)


@app.get("/banks/{bank_id}/reviews")
def list_reviews(bank_id: int, db=Depends(get_db)):
    if db.execute("SELECT 1 FROM banks WHERE id = ?", (bank_id,)).fetchone() is None:
        raise HTTPException(404, "Bank nicht gefunden.")
    rows = db.execute(
        "SELECT * FROM bank_reviews WHERE bank_id = ? ORDER BY created_at DESC, id DESC",
        (bank_id,),
    ).fetchall()
    return [dict(r) for r in rows]


@app.post("/banks/{bank_id}/reviews", status_code=201)
def create_review(bank_id: int, data: schemas.ReviewCreate, db=Depends(get_db)):
    if db.execute("SELECT 1 FROM banks WHERE id = ?", (bank_id,)).fetchone() is None:
        raise HTTPException(404, "Bank nicht gefunden.")
    cur = db.execute(
        "INSERT INTO bank_reviews (bank_id, author, rating, friendliness, comment) "
        "VALUES (?, ?, ?, ?, ?)",
        (bank_id, data.author or "Anonym", data.rating, data.friendliness, data.comment),
    )
    db.commit()
    return dict(db.execute("SELECT * FROM bank_reviews WHERE id = ?", (cur.lastrowid,)).fetchone())


# =====================================================================
# Szenario-Check
# =====================================================================

@app.post("/simulate")
def simulate(data: schemas.SimulationRequest, db=Depends(get_db)):
    return services.run_simulation(db, data.item, data.cost)

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)