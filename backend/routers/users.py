from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend import crud, models, schemas
from backend.auth import get_current_user, get_password_hash, verify_password
from backend.database import get_db

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me", response_model=schemas.UserProfile)
def get_me(current_user: models.User = Depends(get_current_user)):
    return current_user


@router.put("/profile", response_model=schemas.UserProfile)
def update_profile(
    profile_data: schemas.ProfileUpdate,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if profile_data.full_name:
        current_user.full_name = profile_data.full_name.strip()

    if profile_data.phone:
        existing = crud.get_user_by_phone(db, profile_data.phone)
        if existing and existing.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Phone number is already taken by another account.",
            )
        current_user.phone = profile_data.phone.strip()

    if profile_data.upi_id:
        existing_upi = crud.get_user_by_upi(db, profile_data.upi_id)
        if existing_upi and existing_upi.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="UPI ID is already taken by another account.",
            )
        current_user.upi_id = profile_data.upi_id.strip().lower()

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/change-password")
def change_password(
    pwd_data: schemas.PasswordChange,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(pwd_data.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect current password.",
        )

    current_user.password_hash = get_password_hash(pwd_data.new_password)
    db.commit()
    return {"message": "Password changed successfully."}
