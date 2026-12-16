import os
import smtplib

from email.message import EmailMessage

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import SessionLocal, Comment
from auth import admin_only, customer_only

from dotenv import load_dotenv

load_dotenv()

router = APIRouter(prefix="/comments", tags=["Comments"])


# DATABASE
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# EMAIL NOTIFICATION
def send_email(subject, message):

    try:
        email = EmailMessage()

        email["Subject"] = subject
        email["From"] = os.getenv("EMAIL_ADDRESS")
        email["To"] = os.getenv("ADMIN_EMAIL")

        email.set_content(message)

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:

            server.login(
                os.getenv("EMAIL_ADDRESS"),
                os.getenv("EMAIL_PASSWORD")
            )

            server.send_message(email)

        return True

    except Exception as e:
        print("Email Error:", e)
        return False


# COMMENT INPUT
class CommentInput(BaseModel):
    comment_text: str


# CUSTOMER ADD
@router.post("/add")
def add_comment(
    data: CommentInput,
    db: Session = Depends(get_db),
    customer=Depends(customer_only)
):

    if not data.comment_text.strip():
        raise HTTPException(400, "Comment cannot be empty")

    comment = Comment(
        user_id=customer.id,
        comment_text=data.comment_text
    )

    db.add(comment)
    db.commit()
    db.refresh(comment)

    send_email(
        "New Customer Comment",
        f"Customer ID: {customer.id}\nComment: {comment.comment_text}"
    )

    return {
        "message": "Comment Added Successfully",
        "comment_id": comment.id
    }


# CUSTOMER VIEW
@router.get("/customer/view")
def customer_view(
    db: Session = Depends(get_db),
    customer=Depends(customer_only)
):

    return db.query(Comment).filter(
        Comment.user_id == customer.id
    ).all()


# ADMIN VIEW ALL
@router.get("/admin/view")
def admin_view(
    db: Session = Depends(get_db),
    admin=Depends(admin_only)
):

    return db.query(Comment).order_by(
        Comment.id.desc()
    ).all()


# CUSTOMER EDIT
@router.put("/edit/{comment_id}")
def edit_comment(
    comment_id: int,
    data: CommentInput,
    db: Session = Depends(get_db),
    customer=Depends(customer_only)
):

    comment = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.user_id == customer.id
    ).first()

    if not comment:
        raise HTTPException(404, "Comment not found")

    if not data.comment_text.strip():
        raise HTTPException(400, "Comment cannot be empty")

    comment.comment_text = data.comment_text

    db.commit()

    send_email(
        "Customer Comment Updated",
        f"Customer ID: {customer.id}\nUpdated Comment: {comment.comment_text}"
    )

    return {"message": "Comment Updated Successfully"}


# CUSTOMER DELETE
@router.delete("/delete/{comment_id}")
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    customer=Depends(customer_only)
):

    comment = db.query(Comment).filter(
        Comment.id == comment_id,
        Comment.user_id == customer.id
    ).first()

    if not comment:
        raise HTTPException(404, "Comment not found")

    old_comment = comment.comment_text

    db.delete(comment)
    db.commit()

    send_email(
        "Customer Comment Deleted",
        f"Customer ID: {customer.id}\nDeleted Comment: {old_comment}"
    )

    return {"message": "Comment Deleted Successfully"}