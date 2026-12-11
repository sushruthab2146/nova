import datetime
import enum
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import relationship

from backend.config import DEFAULT_IFSC_CODE
from backend.database import Base


def utc_now() -> datetime.datetime:
    """Return current UTC timestamp (naive for consistent SQLite storage)."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class TransactionType(str, enum.Enum):
    SEND = "SEND"
    RECEIVE = "RECEIVE"
    DEPOSIT = "DEPOSIT"
    WITHDRAW = "WITHDRAW"


class TransactionStatus(str, enum.Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    PENDING = "PENDING"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    account_number = Column(String, unique=True, index=True, nullable=False)
    ifsc_code = Column(String, default=DEFAULT_IFSC_CODE, nullable=False)
    upi_id = Column(String, unique=True, index=True, nullable=False)
    balance = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=utc_now)

    sent_transactions = relationship(
        "Transaction", foreign_keys="Transaction.sender_id", back_populates="sender"
    )
    received_transactions = relationship(
        "Transaction", foreign_keys="Transaction.receiver_id", back_populates="receiver"
    )


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    transaction_id = Column(String, unique=True, index=True, nullable=False)
    upi_ref = Column(String, unique=True, index=True, nullable=True)
    sender_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    receiver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String, nullable=False)
    description = Column(String, nullable=True)
    status = Column(String, default=TransactionStatus.SUCCESS.value, nullable=False)
    created_at = Column(DateTime, default=utc_now)

    sender = relationship("User", foreign_keys=[sender_id], back_populates="sent_transactions")
    receiver = relationship("User", foreign_keys=[receiver_id], back_populates="received_transactions")
