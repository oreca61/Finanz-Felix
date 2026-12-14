# Finanz Felix – Backend

FastAPI + SQLite (`sqlite3`, ohne ORM). Die Datenbank `finanz_felix.db` wird beim ersten Start automatisch angelegt.

    pip install -r requirements.txt
    uvicorn main:app --reload

Für die Kundenkonten läuft in einem zweiten Terminal die simulierte Bank:

    uvicorn mock_bank:app --port 8001

Tests ausführen:

    pytest

API-Doku (Swagger): http://127.0.0.1:8000/docs

| Bereich | Endpoints |
|---|---|
| REQ-01 Buchungen | `GET/POST /transactions`, `DELETE /transactions/{id}`, `GET /summary` |
| REQ-02/12 Banken | `GET /banks?search=&sort=rating\|friendliness`, `GET /banks/compare?ids=1,2`, `POST /banks`, `GET /banks/{id}`, `GET/POST /banks/{id}/reviews` |
| REQ-03 Frühwarnung | `GET /warning` |
| REQ-04 Sparziel | `GET/PUT/DELETE /savings-goal`, `POST /savings-goal/deposit`, `POST /savings-goal/reset` |
| REQ-05 Trend | `GET /trend?months=6` |
| REQ-06 Verträge | `GET/POST /contracts`, `PATCH/DELETE /contracts/{id}`, `POST /contracts/{id}/renew`, `GET /contracts/reminders`, `GET /contracts/detect` |
| Schulden | `GET/POST /debts`, `PATCH/DELETE /debts/{id}` |
| Szenario-Check | `POST /simulate` |
| Kundenkonten | `GET/POST /accounts`, `GET/DELETE /accounts/{id}`, `POST /accounts/{id}/sync` |

Hinweis: Single-User, keine Anmeldung. CORS ist offen (nur für Entwicklung).

## Bankanbindung

Die Bank wird durch `mock_bank.py` simuliert (keine echten Bankdaten). `bank_client.py` ruft sie per REST ab; die Adresse ist über `BANK_API_URL` änderbar. Eine echte Bank würde zusätzlich Anmeldung und ein anderes Antwortformat erfordern.

Testkonten: Bank 1 `AT000000000000000001`, Bank 2 `AT000000000000000002`, Bank 3 `AT000000000000000003`

| Fehler | Status |
|---|---|
| Konto oder Bank unbekannt | 404 |
| Konto bereits gespeichert | 409 |
| Ungültige Eingabe | 422 |
| Ungültige Antwort der Bank | 502 |
| Bank nicht erreichbar | 503 |
| Zeitüberschreitung | 504 |
