from fastapi import APIRouter, Depends

from backend import models, schemas
from backend.auth import get_current_user

router = APIRouter(prefix="/account", tags=["Account"])


@router.get("/balance", response_model=schemas.BalanceResponse)
def get_balance(current_user: models.User = Depends(get_current_user)):
    return {
        "balance": current_user.balance,
        "account_number": current_user.account_number,
        "ifsc_code": current_user.ifsc_code,
        "upi_id": current_user.upi_id,
    }
