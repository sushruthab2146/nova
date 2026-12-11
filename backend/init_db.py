from backend import crud, models, schemas
from backend.database import Base, SessionLocal, engine

DEMO_USERS = [
    {
        "full_name": "Rahul Sharma",
        "email": "rahul@demo.com",
        "phone": "9876543210",
        "password": "password123",
        "account_number": "1001002001",
        "balance": 5000.0,
    },
    {
        "full_name": "Priya Patel",
        "email": "priya@demo.com",
        "phone": "9876543211",
        "password": "password123",
        "account_number": "1001002002",
        "balance": 3500.0,
    },
    {
        "full_name": "Arjun Kumar",
        "email": "arjun@demo.com",
        "phone": "9876543212",
        "password": "password123",
        "account_number": "1001002003",
        "balance": 2000.0,
    },
]


def seed_demo_users(db) -> bool:
    """Seed demo users if none of them exist yet. Returns True if seeded."""
    if db.query(models.User).filter(models.User.email == "rahul@demo.com").first():
        return False

    for udata in DEMO_USERS:
        reg_schema = schemas.UserRegister(
            full_name=udata["full_name"],
            email=udata["email"],
            phone=udata["phone"],
            password=udata["password"],
        )
        user = crud.create_user(db, reg_schema, initial_balance=udata["balance"])
        user.account_number = udata["account_number"]
        db.commit()
        db.refresh(user)

    return True


def init_db(reset: bool = True) -> None:
    """Initialize database schema and seed demo users."""
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seeded = seed_demo_users(db)
        if seeded:
            print("Database initialized with demo users.")
        else:
            print("Demo data already present.")
    finally:
        db.close()


if __name__ == "__main__":
    init_db(reset=True)
