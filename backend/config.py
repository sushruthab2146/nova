import os
from dotenv import load_dotenv

load_dotenv()

BANK_NAME = os.getenv("BANK_NAME", "NovaBank")
UPI_HANDLE = os.getenv("UPI_HANDLE", "novabank")
DEFAULT_IFSC_CODE = os.getenv("DEFAULT_IFSC_CODE", "NOVA0001001")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-in-production-jwt-secret-key-2026")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./banking.db")
