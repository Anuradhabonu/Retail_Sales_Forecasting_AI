import os

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db, Product, Cart, Order, User
from auth import admin_only
from email_notifications import send_email

router = APIRouter(prefix="/admin", tags=["Admin"])


class ProductData(BaseModel):
    name: str
    description: str
    price: float
    quantity: int = Field(default=10, ge=1)


class StockData(BaseModel):
    quantity: int = Field(ge=1)


@router.post("/products")
def add_product(
    data: ProductData,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):

    product = Product(
        name=data.name,
        description=data.description,
        price=data.price,
        quantity=data.quantity
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    
    send_email(
        user.email,
        "Product Added Successfully",
        f"New product added successfully.\n\n"
        f"Product: {product.name}\n"
        f"Price: {product.price}\n"
        f"Quantity: {product.quantity}"
    )

    return {
        "message": "Product Added Successfully",
        "product_id": product.id,
        "name": product.name,
        "quantity": product.quantity
    }



@router.get("/products")
def view_products(
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    return db.query(Product).all()



@router.put("/products/{product_id}/stock")
def update_stock(
    product_id: int,
    data: StockData,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(404, "Product Not Found")

    product.quantity = data.quantity

    db.commit()

    
    send_email(
        user.email,
        "Stock Updated",
        f"Product stock updated successfully.\n\n"
        f"Product: {product.name}\n"
        f"New Quantity: {product.quantity}"
    )

    return {
        "message": "Stock Updated",
        "quantity": product.quantity
    }



@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(404, "Product Not Found")

    used = db.query(Cart).filter(
        Cart.product_id == product_id
    ).first()

    ordered = db.query(Order).filter(
        Order.product_id == product_id
    ).first()

    if used or ordered:
        raise HTTPException(400, "Product Already Used")

    product_name = product.name

    db.delete(product)
    db.commit()

    send_email(
        user.email,
        "Product Deleted",
        f"Product deleted successfully.\n\n"
        f"Product: {product_name}"
    )

    return {"message": "Product Deleted Successfully"}



@router.get("/carts")
def view_carts(
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):

    carts = db.query(Cart).all()

    result = []

    for cart in carts:

        product = db.query(Product).filter(
            Product.id == cart.product_id
        ).first()

        customer = db.query(User).filter(
            User.id == cart.user_id
        ).first()

        result.append({
            "cart_id": cart.id,
            "customer_email": customer.email if customer else None,
            "product_name": product.name if product else None,
            "quantity": cart.quantity
        })

    return result



@router.get("/orders")
def view_orders(
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    return db.query(Order).all()