# Finanz Felix – Backend

FastAPI + SQLite (`sqlite3`, ohne ORM). Die Datenbank `finanz_felix.db` wird beim ersten Start automatisch angelegt.

    pip install -r requirements.txt
    uvicorn main:app --reload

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

Hinweis: Single-User, keine Anmeldung. CORS ist offen (nur für Entwicklung).
