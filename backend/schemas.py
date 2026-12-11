import re
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

UPI_ID_PATTERN = re.compile(r"^[a-zA-Z0-9._-]+@[a-zA-Z0-9]+$")
UPI_SUFFIX_PATTERN = re.compile(r"^[a-zA-Z0-9._-]+$")


def validate_upi_id(upi_id: str) -> bool:
    """Return True if upi_id matches standard VPA format name@bankhandle."""
    return bool(UPI_ID_PATTERN.match(upi_id.strip()))


def normalize_phone(phone: str) -> str:
    """Strip non-digits and validate that at least 10 digits remain."""
    cleaned = re.sub(r"\D", "", phone)
    if len(cleaned) < 10 or len(cleaned) > 15:
        raise ValueError("Phone number must contain between 10 and 15 digits.")
    return cleaned


def round_amount(value: float) -> float:
    """Validate positive monetary amount and round to 2 decimal places."""
    if value <= 0:
        raise ValueError("Amount must be greater than 0.")
    return round(float(value), 2)


class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str
    password: str = Field(..., min_length=6, max_length=128)
    custom_upi_suffix: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("custom_upi_suffix")
    @classmethod
    def check_upi_suffix(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        cleaned = v.strip().lower()
        if not UPI_SUFFIX_PATTERN.match(cleaned):
            raise ValueError("Custom UPI handle may only contain letters, numbers, '.', '_', or '-'.")
        return cleaned


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    phone: str
    account_number: str
    ifsc_code: str
    upi_id: str
    balance: float
    created_at: datetime


class PasswordChange(BaseModel):
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=100)
    phone: Optional[str] = None
    upi_id: Optional[str] = None

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return normalize_phone(v)

    @field_validator("upi_id")
    @classmethod
    def check_upi(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        if not validate_upi_id(v):
            raise ValueError("Invalid UPI ID format. Use format: name@bankhandle")
        return v.strip().lower()


class SendMoneyRequest(BaseModel):
    receiver_identifier: str = Field(..., min_length=2)
    amount: float = Field(..., gt=0)
    note: Optional[str] = Field(None, max_length=160)

    @field_validator("amount")
    @classmethod
    def check_amount(cls, v: float) -> float:
        return round_amount(v)


class UPIPaymentRequest(BaseModel):
    """Standard UPI-compatible payment request."""

    pa: str
    am: float = Field(..., gt=0)
    tn: Optional[str] = Field(None, max_length=160)
    cu: str = "INR"

    @field_validator("pa")
    @classmethod
    def validate_payee_upi(cls, v: str) -> str:
        if not validate_upi_id(v):
            raise ValueError("Invalid UPI VPA (Virtual Payment Address). Format: name@bankhandle")
        return v.strip().lower()

    @field_validator("am")
    @classmethod
    def check_amount(cls, v: float) -> float:
        return round_amount(v)


class DepositRequest(BaseModel):
    amount: float = Field(..., gt=0)

    @field_validator("amount")
    @classmethod
    def check_amount(cls, v: float) -> float:
        return round_amount(v)


class WithdrawRequest(BaseModel):
    amount: float = Field(..., gt=0)

    @field_validator("amount")
    @classmethod
    def check_amount(cls, v: float) -> float:
        return round_amount(v)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    transaction_id: str
    upi_ref: Optional[str] = None
    sender_id: Optional[int]
    receiver_id: Optional[int]
    sender_name: Optional[str] = None
    receiver_name: Optional[str] = None
    sender_upi: Optional[str] = None
    receiver_upi: Optional[str] = None
    amount: float
    transaction_type: str
    description: Optional[str]
    status: str
    created_at: datetime


class BalanceResponse(BaseModel):
    balance: float
    account_number: str
    ifsc_code: str
    upi_id: str


class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserProfile
