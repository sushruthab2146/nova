import random
import string
import uuid
from typing import List, Optional

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session, joinedload

from backend import models, schemas
from backend.auth import get_password_hash, verify_password
from backend.config import DEFAULT_IFSC_CODE, UPI_HANDLE


def generate_account_number(db: Session) -> str:
    """Generate a unique 10-digit bank account number."""
    while True:
        candidate = f"1000{random.randint(100000, 999999)}"
        exists = db.query(models.User.id).filter(models.User.account_number == candidate).first()
        if not exists:
            return candidate


def generate_txn_id() -> str:
    """Generate a unique 11-character transaction reference ID."""
    return f"TXN{uuid.uuid4().hex[:8].upper()}"


def generate_upi_ref() -> str:
    """Generate a 12-digit numeric UPI Reference Number."""
    return "".join(random.choices(string.digits, k=12))


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.email == email.strip().lower()).first()


def get_user_by_phone(db: Session, phone: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.phone == phone.strip()).first()


def get_user_by_upi(db: Session, upi_id: str) -> Optional[models.User]:
    return db.query(models.User).filter(models.User.upi_id == upi_id.strip().lower()).first()


def get_user_by_identifier(db: Session, identifier: str) -> Optional[models.User]:
    """Lookup a user by email, phone number, account number, or UPI ID."""
    raw = identifier.strip()
    lowered = raw.lower()
    return (
        db.query(models.User)
        .filter(
            or_(
                models.User.email == lowered,
                models.User.phone == raw,
                models.User.account_number == raw,
                models.User.upi_id == lowered,
            )
        )
        .first()
    )


def create_user(db: Session, user: schemas.UserRegister, initial_balance: float = 0.0) -> models.User:
    """Create a new user with hashed password, unique account number, and unique UPI ID."""
    hashed_pwd = get_password_hash(user.password)
    acc_num = generate_account_number(db)

    base_suffix = (
        user.custom_upi_suffix.strip().lower()
        if user.custom_upi_suffix
        else user.email.split("@")[0].lower()
    )
    upi_candidate = f"{base_suffix}@{UPI_HANDLE}"
    while get_user_by_upi(db, upi_candidate):
        upi_candidate = f"{base_suffix}{random.randint(10, 999)}@{UPI_HANDLE}"

    db_user = models.User(
        full_name=user.full_name.strip(),
        email=user.email.lower().strip(),
        phone=user.phone.strip(),
        password_hash=hashed_pwd,
        account_number=acc_num,
        ifsc_code=DEFAULT_IFSC_CODE,
        upi_id=upi_candidate,
        balance=round(float(initial_balance), 2),
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def authenticate_user(db: Session, email: str, password: str) -> Optional[models.User]:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.password_hash):
        return None
    return user


def deposit_money(db: Session, user_id: int, amount: float) -> models.Transaction:
    """Credit a simulated deposit into the user's account atomically."""
    user = db.query(models.User).filter(models.User.id == user_id).with_for_update().first()
    if not user:
        raise ValueError("User account not found.")

    user.balance = round(user.balance + amount, 2)

    txn = models.Transaction(
        transaction_id=generate_txn_id(),
        sender_id=None,
        receiver_id=user.id,
        amount=round(amount, 2),
        transaction_type=models.TransactionType.DEPOSIT.value,
        description="Demo Account Deposit",
        status=models.TransactionStatus.SUCCESS.value,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


def withdraw_money(db: Session, user_id: int, amount: float) -> models.Transaction:
    """Debit a simulated withdrawal from the user's account after balance validation."""
    user = db.query(models.User).filter(models.User.id == user_id).with_for_update().first()
    if not user:
        raise ValueError("User account not found.")
    if user.balance < amount:
        raise ValueError("Insufficient balance for this withdrawal.")

    user.balance = round(user.balance - amount, 2)

    txn = models.Transaction(
        transaction_id=generate_txn_id(),
        sender_id=user.id,
        receiver_id=None,
        amount=round(amount, 2),
        transaction_type=models.TransactionType.WITHDRAW.value,
        description="Demo Cash Withdrawal",
        status=models.TransactionStatus.SUCCESS.value,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


def send_money(
    db: Session,
    sender_id: int,
    receiver_identifier: str,
    amount: float,
    note: Optional[str] = None,
    with_upi_ref: bool = False,
) -> models.Transaction:
    """Atomically transfer funds from sender to receiver identified by UPI, email, phone, or account number."""
    sender = db.query(models.User).filter(models.User.id == sender_id).with_for_update().first()
    if not sender:
        raise ValueError("Sender account not found.")

    receiver = get_user_by_identifier(db, receiver_identifier)
    if not receiver:
        raise ValueError(
            f"Receiver '{receiver_identifier}' not found. "
            f"Enter a valid UPI ID (e.g. name@{UPI_HANDLE}), email, phone, or account number."
        )

    if sender.id == receiver.id:
        raise ValueError("You cannot send money to yourself.")

    if sender.balance < amount:
        raise ValueError("Insufficient balance for this transfer.")

    sender.balance = round(sender.balance - amount, 2)
    receiver.balance = round(receiver.balance + amount, 2)

    description = f"Payment to {receiver.full_name}"
    if note and note.strip():
        description += f" ({note.strip()})"

    txn = models.Transaction(
        transaction_id=generate_txn_id(),
        upi_ref=generate_upi_ref() if with_upi_ref else None,
        sender_id=sender.id,
        receiver_id=receiver.id,
        amount=round(amount, 2),
        transaction_type=models.TransactionType.SEND.value,
        description=description,
        status=models.TransactionStatus.SUCCESS.value,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


def get_user_transactions(
    db: Session,
    user_id: int,
    query: Optional[str] = None,
    txn_type: Optional[str] = None,
    limit: int = 100,
) -> List[models.Transaction]:
    """Return transactions involving user_id with optional type filter and keyword search."""
    tx_query = (
        db.query(models.Transaction)
        .options(joinedload(models.Transaction.sender), joinedload(models.Transaction.receiver))
        .filter(
            or_(
                models.Transaction.sender_id == user_id,
                models.Transaction.receiver_id == user_id,
            )
        )
    )

    if txn_type and txn_type.upper() != "ALL":
        kind = txn_type.upper()
        if kind == models.TransactionType.SEND.value:
            tx_query = tx_query.filter(
                models.Transaction.transaction_type == models.TransactionType.SEND.value,
                models.Transaction.sender_id == user_id,
            )
        elif kind == models.TransactionType.RECEIVE.value:
            tx_query = tx_query.filter(
                models.Transaction.receiver_id == user_id,
                models.Transaction.transaction_type.in_(
                    [models.TransactionType.SEND.value, models.TransactionType.RECEIVE.value]
                ),
            )
        else:
            tx_query = tx_query.filter(models.Transaction.transaction_type == kind)

    if query and query.strip():
        search_pattern = f"%{query.strip()}%"
        tx_query = tx_query.filter(
            or_(
                models.Transaction.transaction_id.ilike(search_pattern),
                models.Transaction.description.ilike(search_pattern),
                models.Transaction.upi_ref.ilike(search_pattern),
            )
        )

    return tx_query.order_by(desc(models.Transaction.created_at), desc(models.Transaction.id)).limit(limit).all()


def format_transaction_response(txn: models.Transaction, db: Optional[Session] = None) -> dict:
    """Serialize a Transaction ORM instance along with sender/receiver display details."""
    sender = txn.sender
    receiver = txn.receiver

    if db is not None:
        if sender is None and txn.sender_id is not None:
            sender = db.query(models.User).filter(models.User.id == txn.sender_id).first()
        if receiver is None and txn.receiver_id is not None:
            receiver = db.query(models.User).filter(models.User.id == txn.receiver_id).first()

    return {
        "id": txn.id,
        "transaction_id": txn.transaction_id,
        "upi_ref": txn.upi_ref,
        "sender_id": txn.sender_id,
        "receiver_id": txn.receiver_id,
        "sender_name": sender.full_name if sender else None,
        "receiver_name": receiver.full_name if receiver else None,
        "sender_upi": sender.upi_id if sender else None,
        "receiver_upi": receiver.upi_id if receiver else None,
        "amount": txn.amount,
        "transaction_type": txn.transaction_type,
        "description": txn.description,
        "status": txn.status,
        "created_at": txn.created_at,
    }
