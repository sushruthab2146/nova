import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app

TEST_DB_PATH = "./test_banking.db"
SQLALCHEMY_DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists(TEST_DB_PATH):
        try:
            os.remove(TEST_DB_PATH)
        except OSError:
            pass


client = TestClient(app)


def register_and_login(full_name: str, email: str, phone: str, password: str = "password123", custom_upi: str = None):
    payload = {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "password": password,
    }
    if custom_upi:
        payload["custom_upi_suffix"] = custom_upi

    reg_res = client.post("/auth/register", json=payload)
    assert reg_res.status_code == 201, reg_res.text

    login_res = client.post("/auth/login", json={"email": email, "password": password})
    assert login_res.status_code == 200, login_res.text
    token = login_res.json()["access_token"]
    return reg_res.json(), {"Authorization": f"Bearer {token}"}


def test_register_login_and_frontend_served():
    user, headers = register_and_login("Test User", "test@example.com", "9998887770", custom_upi="testu")
    assert user["email"] == "test@example.com"
    assert user["upi_id"] == "testu@novabank"
    assert user["balance"] == 0.0

    me_res = client.get("/users/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["full_name"] == "Test User"

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert "NovaBank" in home_res.text


def test_banking_deposit_send_withdraw_and_filters():
    _, h1 = register_and_login("Alice", "alice@example.com", "9111111111")
    u2, h2 = register_and_login("Bob", "bob@example.com", "9222222222")

    # Deposit
    dep = client.post("/transactions/deposit", json={"amount": 1000.0}, headers=h1)
    assert dep.status_code == 200
    assert dep.json()["amount"] == 1000.0

    # Send by email
    send_res = client.post(
        "/transactions/send",
        json={"receiver_identifier": "bob@example.com", "amount": 350.0, "note": "Lunch"},
        headers=h1,
    )
    assert send_res.status_code == 200
    tx_id = send_res.json()["transaction_id"]

    # UPI Pay
    upi_res = client.post(
        "/transactions/upi/pay",
        json={"pa": u2["upi_id"], "am": 150.0, "tn": "Coffee"},
        headers=h1,
    )
    assert upi_res.status_code == 200
    assert upi_res.json()["upi_ref"] is not None
    assert len(upi_res.json()["upi_ref"]) == 12

    # Balances check (1000 - 350 - 150 = 500 for Alice; 500 for Bob)
    assert client.get("/account/balance", headers=h1).json()["balance"] == 500.0
    assert client.get("/account/balance", headers=h2).json()["balance"] == 500.0

    # Withdraw
    wd = client.post("/transactions/withdraw", json={"amount": 200.0}, headers=h1)
    assert wd.status_code == 200
    assert client.get("/account/balance", headers=h1).json()["balance"] == 300.0

    # Insufficient funds
    fail_wd = client.post("/transactions/withdraw", json={"amount": 9000.0}, headers=h1)
    assert fail_wd.status_code == 400

    # Self-transfer blocked
    self_tx = client.post(
        "/transactions/send",
        json={"receiver_identifier": "alice@example.com", "amount": 10.0},
        headers=h1,
    )
    assert self_tx.status_code == 400

    # Filters: Bob filtering by RECEIVE sees the 2 incoming transfers
    bob_received = client.get("/transactions", params={"type": "RECEIVE"}, headers=h2)
    assert bob_received.status_code == 200
    assert len(bob_received.json()) == 2

    # Search by TXN ID
    search = client.get("/transactions", params={"query": tx_id}, headers=h1)
    assert search.status_code == 200
    assert len(search.json()) == 1


def test_qr_pdf_upi_validate_and_profile_security():
    _, h1 = register_and_login("Charlie", "charlie@example.com", "9333333333")
    u2, _ = register_and_login("Dana", "dana@example.com", "9444444444")

    # UPI validate
    val_ok = client.get("/transactions/upi/validate", params={"upi_id": u2["upi_id"]}, headers=h1)
    assert val_ok.status_code == 200
    assert val_ok.json()["registered"] is True
    assert val_ok.json()["name"] == "Dana"

    val_bad = client.get("/transactions/upi/validate", params={"upi_id": "invalid-upi"}, headers=h1)
    assert val_bad.status_code == 200
    assert val_bad.json()["valid"] is False

    # QR PNG
    qr_res = client.get("/transactions/qr/payment", params={"amount": 250, "note": "Rent"}, headers=h1)
    assert qr_res.status_code == 200
    assert qr_res.headers["content-type"] == "image/png"
    assert qr_res.content[:4] == b"\x89PNG"

    # Deposit + PDF receipt
    dep = client.post("/transactions/deposit", json={"amount": 400.0}, headers=h1).json()
    pdf_res = client.get(f"/transactions/{dep['transaction_id']}/pdf", headers=h1)
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    # Update profile including UPI ID
    upd = client.put(
        "/users/profile",
        json={"full_name": "Charlie Updated", "upi_id": "charlienew@novabank"},
        headers=h1,
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Charlie Updated"
    assert upd.json()["upi_id"] == "charlienew@novabank"

    # Change password & re-login
    pwd_res = client.post(
        "/users/change-password",
        json={"old_password": "password123", "new_password": "newsecret456"},
        headers=h1,
    )
    assert pwd_res.status_code == 200

    bad_login = client.post("/auth/login", json={"email": "charlie@example.com", "password": "password123"})
    assert bad_login.status_code == 401

    good_login = client.post("/auth/login", json={"email": "charlie@example.com", "password": "newsecret456"})
    assert good_login.status_code == 200
