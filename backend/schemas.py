"""Pydantic-Modelle (Request-Bodies) für Finanz Felix."""
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class TransactionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    type: Literal["income", "expense"]
    category: str = "Sonstiges"
    account: str = "Manuelle Buchung"
    booking_date: Optional[date] = None  # Standard: heute
    is_fixed: bool = False
    payment_method: Literal["card", "other"] = "other"


class SavingsGoalSet(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    target_amount: float = Field(gt=0)
    target_date: Optional[date] = None


class Deposit(BaseModel):
    amount: float = Field(gt=0)


class ContractCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    amount: float = Field(gt=0)
    interval: Literal["monthly", "quarterly", "yearly"] = "monthly"
    next_due: date
    notice_days: int = Field(default=14, ge=0, le=365)


class ContractUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    amount: Optional[float] = Field(default=None, gt=0)
    interval: Optional[Literal["monthly", "quarterly", "yearly"]] = None
    next_due: Optional[date] = None
    notice_days: Optional[int] = Field(default=None, ge=0, le=365)
    active: Optional[bool] = None

    @field_validator("*", mode="before")
    @classmethod
    def no_null(cls, value):
        if value is None:
            raise ValueError("darf nicht null sein")
        return value


class DebtCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    total_amount: float = Field(gt=0)
    remaining_amount: Optional[float] = Field(default=None, ge=0)  # Standard: total
    monthly_rate: float = Field(default=0, ge=0)
    interest_rate: float = Field(default=0, ge=0)


class DebtUpdate(BaseModel):
    remaining_amount: Optional[float] = Field(default=None, ge=0)
    monthly_rate: Optional[float] = Field(default=None, ge=0)
    interest_rate: Optional[float] = Field(default=None, ge=0)

    @field_validator("*", mode="before")
    @classmethod
    def no_null(cls, value):
        if value is None:
            raise ValueError("darf nicht null sein")
        return value


class BankCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: Optional[str] = None
    monthly_fee: Optional[float] = Field(default=None, ge=0)
    interest_rate: Optional[float] = Field(default=None, ge=0)


class ReviewCreate(BaseModel):
    author: str = Field(default="Anonym", max_length=60)
    rating: int = Field(ge=1, le=5)
    friendliness: int = Field(ge=1, le=5)
    comment: Optional[str] = Field(default=None, max_length=1000)


class SimulationRequest(BaseModel):
    item: str = "Anschaffung"
    cost: float = Field(ge=0)


class AccountCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    bank_id: int
    iban: str = Field(pattern=r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{11,30}$")  # ohne Leerzeichen
