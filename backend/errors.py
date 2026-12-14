"""Verständliche Fehlermeldungen für ungültige Anfragen."""
import sqlite3

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


async def validation_error(request: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        # z. B. ("body", "amount") -> "amount"
        field = ".".join(str(part) for part in error["loc"][1:]) or "Anfrage"
        messages.append(f"{field}: {error['msg']}")
    return JSONResponse(
        status_code=422,
        content={"detail": "Ungültige Eingabe. " + "; ".join(messages)},
    )


async def database_error(request: Request, exc: sqlite3.IntegrityError):
    return JSONResponse(
        status_code=400,
        content={"detail": "Die Daten konnten nicht gespeichert werden (ungültige Werte)."},
    )
