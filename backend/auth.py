
import os
import random
import smtplib

from datetime import datetime, timedelta
from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from dotenv import load_dotenv

from database import get_db, User

load_dotenv()

router = APIRouter(prefix="/auth", tags=["Authentication"])

SECRET_KEY = os.getenv("SECRET_KEY", "retail_secret_key")
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "").replace(" ", "")

security = HTTPBearer()


class LoginData(BaseModel):
    email: EmailStr


class VerifyData(BaseModel):
    email: EmailStr
    otp: str


def send_otp(email, otp):

    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        raise HTTPException(500, "Email settings missing")

    msg = EmailMessage()
    msg["Subject"] = "Retail Sales OTP"
    msg["From"] = EMAIL_ADDRESS
    msg["To"] = email
    msg.set_content(f"Your OTP is {otp}. Valid for 5 minutes.")

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
            server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
            server.send_message(msg)
    except Exception:
        raise HTTPException(500, "OTP Sending Failed")


def generate_otp(user, db):

    otp = str(random.randint(100000, 999999))

    user.otp = otp
    user.otp_expiry = datetime.now() + timedelta(minutes=5)

    db.commit()

    send_otp(user.email, otp)

    return {"message": "OTP Sent Successfully"}


@router.post("/login")
def login(data: LoginData, db: Session = Depends(get_db)):

    email = data.email.lower()
    user = db.query(User).filter(User.email == email).first()

    if not user:
        raise HTTPException(404, "User Not Found")

    return generate_otp(user, db)



@router.post("/verify-otp")
def verify_otp(data: VerifyData, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == data.email.lower()
    ).first()

    if not user or user.otp != data.otp:
        raise HTTPException(400, "Invalid OTP")

    if not user.otp_expiry or user.otp_expiry < datetime.now():
        raise HTTPException(400, "OTP Expired")

    user.otp = None
    user.otp_expiry = None
    db.commit()

    token = jwt.encode(
        {
            "sub": str(user.id),
            "role": user.role,
            "exp": datetime.utcnow() + timedelta(hours=24)
        },
        SECRET_KEY,
        algorithm="HS256"
    )

    return {
        "message": "Login Successful",
        "user_id": user.id,
        "email": user.email,
        "role": user.role,
        "access_token": token,
        "token_type": "bearer"
    }


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=["HS256"]
        )
        user_id = int(payload["sub"])

    except (JWTError, ValueError, KeyError):
        raise HTTPException(401, "Invalid Token")

    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(401, "User Not Found")

    return user


def admin_only(user=Depends(get_current_user)):

    if user.role != "admin":
        raise HTTPException(403, "Admin Only")

    return user


def customer_only(user=Depends(get_current_user)):

    if user.role != "customer":
        raise HTTPException(403, "Customer Only")

    return user
