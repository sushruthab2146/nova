# NovaBank — Mobile Banking & UPI Simulation

A full-stack educational mobile banking application built with **FastAPI**, **SQLite**, **SQLAlchemy 2.0**, **ReportLab**, **QRCode**, and a mobile-first **HTML/CSS/JS** web interface.

> **Educational Disclaimer**: This project is for demonstration and learning purposes only. No real banking networks, payment gateways, or monetary settlements are involved.

## Features

- **Authentication**: User registration (with optional custom UPI handle), JWT Bearer login, password hashing with `bcrypt`, and logout.
- **Dashboard & Account Management**: Real-time balance view with hide/show toggle, auto-generated 10-digit account number, IFSC code, and UPI ID.
- **Deposits & Withdrawals**: Instant simulated deposits and balance-validated withdrawals.
- **Peer-to-Peer Transfers & UPI Pay**:
  - Send money by UPI ID, email, phone number, or account number (`POST /transactions/send`).
  - Standard UPI payment flow (`POST /transactions/upi/pay`) with 12-digit UPI Reference Number.
  - Live UPI VPA validation (`GET /transactions/upi/validate`).
- **Receive & Dynamic QR Codes**: Backend-generated UPI QR code PNG (`GET /transactions/qr/payment`) with optional embedded amount and note.
- **Transaction History & PDF Receipts**: Search by keyword/ID, filter by type (`ALL`, `SEND`, `RECEIVE`, `DEPOSIT`, `WITHDRAW`), and download vector PDF receipts (`GET /transactions/{id}/pdf`).
- **Profile & Security**: Update full name, phone, or UPI ID (`PUT /users/profile`) and change password (`POST /users/change-password`).

## Project Structure

```
banking/
├── backend/
│   ├── main.py              # FastAPI app, static frontend mount & lifespan seeding
│   ├── config.py            # Environment settings
│   ├── database.py          # SQLAlchemy engine & session dependency
│   ├── models.py            # User & Transaction ORM models
│   ├── schemas.py           # Pydantic v2 validation schemas
│   ├── auth.py              # bcrypt hashing & JWT auth helpers
│   ├── crud.py              # Atomic banking operations & query helpers
│   ├── init_db.py           # CLI seed & reset script
│   └── routers/
│       ├── auth.py          # /auth/*
│       ├── users.py         # /users/*
│       ├── account.py       # /account/*
│       └── transactions.py  # /transactions/*
├── frontend/
│   ├── index.html           # Mobile-first banking UI
│   ├── styles.css           # Responsive mobile shell styles
│   └── app.js               # Client state & API integration
├── tests/
│   └── test_backend.py      # Pytest integration tests
├── .env.example
├── requirements.txt
└── run.py
```

## Setup & Run

```powershell
# Activate virtual environment
.venv\Scripts\activate

# Optional: reset and re-seed demo database
python -m backend.init_db

# Start server (serves both Web UI and API)
python run.py
```

Open `http://127.0.0.1:8000` in your browser for the Mobile Banking Web App, or `http://127.0.0.1:8000/docs` for Swagger API docs.

## Demo Accounts

All demo accounts use password `password123`:

| Name | Email | UPI ID | Initial Balance |
| :--- | :--- | :--- | :--- |
| Rahul Sharma | `rahul@demo.com` | `rahul@novabank` | ₹5,000.00 |
| Priya Patel | `priya@demo.com` | `priya@novabank` | ₹3,500.00 |
| Arjun Kumar | `arjun@demo.com` | `arjun@novabank` | ₹2,000.00 |

## Run Tests

```powershell
.venv\Scripts\python.exe -m pytest tests/test_backend.py -v
```
