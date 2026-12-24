from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.db import get_db
from app.models import User
from app.schemas import (
    CITY_CENTERS,
    ProfileUpdate,
    TokenOut,
    UserLogin,
    UserProfileOut,
    UserSignup,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def signup(payload: UserSignup, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    default_lat, default_lng = CITY_CENTERS.get(payload.city, (12.9716, 77.5946))
    user = User(
        email=payload.email.lower().strip(),
        password_hash=hash_password(payload.password),
        name=payload.name,
        city=payload.city,
        address_line=payload.address_line,
        lat=payload.lat if payload.lat is not None else default_lat,
        lng=payload.lng if payload.lng is not None else default_lng,
        diet=payload.diet,
        allergens=[a.strip().lower() for a in payload.allergens if a.strip()],
        default_budget=payload.default_budget,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id)
    return TokenOut(access_token=token, user=UserProfileOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(user.id)
    return TokenOut(access_token=token, user=UserProfileOut.model_validate(user))


@router.get("/me", response_model=UserProfileOut)
def get_profile(current_user: User = Depends(get_current_user)):
    return UserProfileOut.model_validate(current_user)


@router.put("/me", response_model=UserProfileOut)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    if "city" in data and ("lat" not in data or "lng" not in data):
        clat, clng = CITY_CENTERS.get(data["city"], (current_user.lat, current_user.lng))
        data.setdefault("lat", clat)
        data.setdefault("lng", clng)
    for k, v in data.items():
        setattr(current_user, k, v)
    db.commit()
    db.refresh(current_user)
    return UserProfileOut.model_validate(current_user)
