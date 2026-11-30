"""Berechnungen: Dashboard-Kennzahlen, Frühwarnsystem, Trend, Vertragserkennung."""
import calendar
from datetime import date, timedelta

DEFAULT_FREIBETRAG = 250.0  # gleicher Wert wie im Frontend (runSimulation)
WARNING_HORIZON_DAYS = 30


# ---------- Hilfsfunktionen ----------

def add_months(d: date, months: int) -> date:
    """Addiert Monate und kürzt den Tag, falls der Zielmonat kürzer ist."""
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


INTERVAL_MONTHS = {"monthly": 1, "quarterly": 3, "yearly": 12}


def next_due_after(d: date, interval: str) -> date:
    return add_months(d, INTERVAL_MONTHS[interval])


def current_month() -> str:
    return date.today().strftime("%Y-%m")


def month_sum(db, month: str, tx_type: str, only_fixed: bool = False) -> float:
    sql = (
        "SELECT COALESCE(SUM(amount), 0) FROM transactions "
        "WHERE type = ? AND substr(booking_date, 1, 7) = ?"
    )
    if only_fixed:
        sql += " AND is_fixed = 1"
    return round(db.execute(sql, (tx_type, month)).fetchone()[0], 2)


def total_balance(db) -> float:
    """Einnahmen minus Ausgaben über alle Buchungen."""
    row = db.execute(
        "SELECT COALESCE(SUM(CASE WHEN type = 'income' THEN amount ELSE -amount END), 0) "
        "FROM transactions"
    ).fetchone()
    return round(row[0], 2)


def average_monthly_income(db) -> float:
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0), COUNT(DISTINCT substr(booking_date, 1, 7)) "
        "FROM transactions WHERE type = 'income'"
    ).fetchone()
    if row[1] == 0:
        return 0.0
    return round(row[0] / row[1], 2)


def planned_contract_costs(db, days: int = WARNING_HORIZON_DAYS) -> float:
    today = date.today()
    limit = today + timedelta(days=days)
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM contracts "
        "WHERE active = 1 AND next_due >= ? AND next_due <= ?",
        (today.isoformat(), limit.isoformat()),
    ).fetchone()
    return round(row[0], 2)


# ---------- REQ-03: Frühwarnsystem ----------

def build_warning(db) -> dict:
    month = current_month()
    balance = total_balance(db)
    fixed = month_sum(db, month, "expense", only_fixed=True)
    planned = planned_contract_costs(db)
    available = round(balance - planned, 2)

    if available < 0:
        status = "warning"
        message = (
            "Geplante Ausgaben übersteigen deinen verfügbaren Freibetrag. "
            "Buche Ausgaben um!"
        )
    elif balance < fixed:
        status = "warning"
        message = "Dein Liquiditäts-Puffer deckt deine Fixkosten nicht ab."
    else:
        status = "ok"
        message = (
            "Keine Engpässe prognostiziert. "
            "Dein Liquiditäts-Puffer deckt deine Fixkosten ab."
        )

    return {
        "status": status,
        "message": message,
        "balance": balance,
        "fixed_costs": fixed,
        "planned_contract_costs": planned,
        "available_after_planned": available,
        "horizon_days": WARNING_HORIZON_DAYS,
    }


# ---------- Dashboard-Kennzahlen (KPI-Karten) ----------

def build_summary(db, month: str) -> dict:
    income = month_sum(db, month, "income")
    expense = month_sum(db, month, "expense")
    fixed = month_sum(db, month, "expense", only_fixed=True)

    auto_saved = db.execute(
        "SELECT COALESCE(SUM(round_up), 0) FROM transactions "
        "WHERE substr(booking_date, 1, 7) = ?",
        (month,),
    ).fetchone()[0]

    debt_row = db.execute(
        "SELECT COUNT(*), COALESCE(SUM(remaining_amount), 0), "
        "COALESCE(SUM(total_amount), 0) FROM debts WHERE remaining_amount > 0"
    ).fetchone()

    return {
        "month": month,
        "income": income,
        "expense": expense,
        "fixed_costs": fixed,
        "balance_month": round(income - expense, 2),
        "emergency_fund": total_balance(db),
        # Empfehlung im Frontend: 3 Monatsgehälter
        "emergency_fund_recommended": round(average_monthly_income(db) * 3, 2),
        "auto_saved": round(auto_saved, 2),
        "debt": {
            "active_count": debt_row[0],
            "remaining": round(debt_row[1], 2),
            "original": round(debt_row[2], 2),
            "debt_free": debt_row[0] == 0,
        },
    }


# ---------- REQ-05: Monatsvergleich ----------

def build_trend(db, months: int) -> dict:
    today = date.today().replace(day=1)
    result = []
    for i in range(months - 1, -1, -1):
        key = add_months(today, -i).strftime("%Y-%m")
        income = month_sum(db, key, "income")
        expense = month_sum(db, key, "expense")
        saved = round(income - expense, 2)
        rate = round(saved / income * 100, 1) if income > 0 else None
        result.append(
            {
                "month": key,
                "income": income,
                "expense": expense,
                "saved": saved,
                "savings_rate": rate,
            }
        )

    with_data = [m for m in result if m["income"] > 0 or m["expense"] > 0]
    if len(with_data) < 2:
        tip = "Füge Buchungen hinzu, um Auswertungen zu erhalten."
    else:
        last, prev = with_data[-1], with_data[-2]
        if last["expense"] > prev["expense"]:
            diff = round(last["expense"] - prev["expense"], 2)
            tip = f"Deine Ausgaben sind gegenüber dem Vormonat um {diff:.2f} € gestiegen."
        else:
            diff = round(prev["expense"] - last["expense"], 2)
            tip = f"Stark: Du hast gegenüber dem Vormonat {diff:.2f} € weniger ausgegeben."

    return {"months": result, "tip": tip, "enough_data": len(with_data) >= 2}


# ---------- REQ-06: Vertragserkennung ----------

def detect_contracts(db) -> list:
    """
    Findet Ausgaben, die in mindestens 2 verschiedenen Monaten mit gleichem Namen
    und gleichem Betrag gebucht wurden, und die noch kein Vertrag sind.
    """
    rows = db.execute(
        """
        SELECT MIN(name) AS name, amount,
               COUNT(DISTINCT substr(booking_date, 1, 7)) AS months,
               MAX(booking_date) AS last_date
        FROM transactions
        WHERE type = 'expense'
        GROUP BY lower(name), amount
        HAVING months >= 2
        ORDER BY last_date DESC
        """
    ).fetchall()

    known = {r[0].lower() for r in db.execute("SELECT name FROM contracts").fetchall()}
    suggestions = []
    for r in rows:
        if r["name"].lower() in known:
            continue
        last = date.fromisoformat(r["last_date"])
        suggestions.append(
            {
                "name": r["name"],
                "amount": r["amount"],
                "occurrences": r["months"],
                "last_booking": r["last_date"],
                "interval": "monthly",
                "next_due": add_months(last, 1).isoformat(),
            }
        )
    return suggestions


# ---------- Szenario-Check ----------

def run_simulation(db, item: str, cost: float) -> dict:
    month = current_month()
    income = month_sum(db, month, "income")
    expense = month_sum(db, month, "expense")

    if income > 0:
        freibetrag = max(0.0, round(income - expense, 2))
    else:
        freibetrag = DEFAULT_FREIBETRAG  # noch keine Daten -> Standardwert

    if cost <= freibetrag:
        return {
            "verdict": "ok",
            "freibetrag": freibetrag,
            "message": (
                f'Grünes Licht: Die Kosten für "{item}" ({cost:.2f} €) liegen im '
                "sicheren Rahmen deines monatlichen Freibetrags."
            ),
            "suggested_monthly_saving": None,
        }
    return {
        "verdict": "save",
        "freibetrag": freibetrag,
        "message": (
            f'Empfehlung: Für "{item}" ({cost:.2f} €) empfiehlt Felix das Anlegen '
            "eines Unterkontos mit einer Sparrate von 3 Monaten."
        ),
        "suggested_monthly_saving": round(cost / 3, 2),
    }
