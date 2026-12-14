"""SQLite-Datenbank für Finanz Felix (ohne ORM, nur sqlite3)."""
import os
import sqlite3

DB_PATH = os.environ.get(
    "FINANZ_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "finanz_felix.db"),
)

SCHEMA = """
-- REQ-01: Einnahmen & Ausgaben
CREATE TABLE IF NOT EXISTS transactions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT    NOT NULL,
    amount         REAL    NOT NULL CHECK (amount > 0),
    type           TEXT    NOT NULL CHECK (type IN ('income', 'expense')),
    category       TEXT    NOT NULL DEFAULT 'Sonstiges',
    account        TEXT    NOT NULL DEFAULT 'Manuelle Buchung',
    booking_date   TEXT    NOT NULL,                 -- ISO: YYYY-MM-DD
    is_fixed       INTEGER NOT NULL DEFAULT 0,       -- Fixkosten ja/nein
    payment_method TEXT    NOT NULL DEFAULT 'other', -- 'card' oder 'other'
    round_up       REAL    NOT NULL DEFAULT 0,       -- Auto-Save (Aufrunden)
    created_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions (booking_date);

-- REQ-04: Sparziel (es gibt genau eine Zeile mit id = 1)
CREATE TABLE IF NOT EXISTS savings_goal (
    id             INTEGER PRIMARY KEY CHECK (id = 1),
    title          TEXT,
    target_amount  REAL NOT NULL DEFAULT 0,
    current_amount REAL NOT NULL DEFAULT 0,
    target_date    TEXT
);
INSERT OR IGNORE INTO savings_goal (id) VALUES (1);

-- REQ-06: Verträge & Abonnements
CREATE TABLE IF NOT EXISTS contracts (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    name                 TEXT    NOT NULL,
    amount               REAL    NOT NULL CHECK (amount > 0),
    interval             TEXT    NOT NULL DEFAULT 'monthly'
                         CHECK (interval IN ('monthly', 'quarterly', 'yearly')),
    next_due             TEXT    NOT NULL,           -- nächste Abbuchung / Verlängerung
    notice_days          INTEGER NOT NULL DEFAULT 14, -- Erinnerung X Tage vorher
    active               INTEGER NOT NULL DEFAULT 1
);

-- Schulden (Dashboard-Karte "Schulden-Entwicklung")
CREATE TABLE IF NOT EXISTS debts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    total_amount     REAL NOT NULL CHECK (total_amount > 0),
    remaining_amount REAL NOT NULL CHECK (remaining_amount >= 0),
    monthly_rate     REAL NOT NULL DEFAULT 0,
    interest_rate    REAL NOT NULL DEFAULT 0          -- Prozent p.a.
);

-- REQ-02 / REQ-12: Banken & Bewertungen
CREATE TABLE IF NOT EXISTS banks (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL UNIQUE,
    description   TEXT,
    monthly_fee   REAL,          -- NULL = unbekannt
    interest_rate REAL           -- Sparzins in % (NULL = unbekannt)
);

CREATE TABLE IF NOT EXISTS bank_reviews (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    bank_id      INTEGER NOT NULL REFERENCES banks (id) ON DELETE CASCADE,
    author       TEXT    NOT NULL DEFAULT 'Anonym',
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    friendliness INTEGER NOT NULL CHECK (friendliness BETWEEN 1 AND 5),
    comment      TEXT,
    created_at   TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_reviews_bank ON bank_reviews (bank_id);

-- Kundenkonten (Daten kommen von der Bank-API)
CREATE TABLE IF NOT EXISTS customer_accounts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT    NOT NULL,
    bank_id       INTEGER NOT NULL REFERENCES banks (id),
    iban          TEXT    NOT NULL UNIQUE,
    balance       REAL    NOT NULL,
    currency      TEXT    NOT NULL,
    synced_at     TEXT    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

# Nur Namen, keine erfundenen Gebühren/Zinsen. Werte kommen später über POST /banks.
SEED_BANKS = [
    "Erste Bank / George",
    "Raiffeisen",
    "Bank Austria",
    "BAWAG",
    "Sparkasse",
    "Volksbank",
    "ING",
    "DKB",
    "N26",
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    conn = get_connection()
    try:
        conn.executescript(SCHEMA)
        for name in SEED_BANKS:
            conn.execute("INSERT OR IGNORE INTO banks (name) VALUES (?)", (name,))
        conn.commit()
    finally:
        conn.close()


def get_db():
    """FastAPI-Dependency: eine Verbindung pro Request."""
    conn = get_connection()
    try:
        yield conn
    finally:
        conn.close()
