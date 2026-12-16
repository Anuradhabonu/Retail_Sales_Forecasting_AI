
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db, Product, Cart, Order, User
from auth import customer_only
from email_notifications import send_email

router = APIRouter(prefix="/customer", tags=["Customer"])


class CartData(BaseModel):
    product_id: int
    quantity: int = Field(ge=1)


@router.get("/products")
def view_products(db: Session = Depends(get_db), user=Depends(customer_only)):
    return db.query(Product).all()


@router.post("/cart")
def add_to_cart(data: CartData, db: Session = Depends(get_db), user=Depends(customer_only)):

    product = db.query(Product).filter(Product.id == data.product_id).first()

    if not product:
        raise HTTPException(404, "Product Not Found")

    if product.quantity < data.quantity:
        raise HTTPException(400, "Insufficient Stock")

    cart = Cart(
        user_id=user.id,
        product_id=product.id,
        quantity=data.quantity
    )

    db.add(cart)
    db.commit()
    db.refresh(cart)

    send_email(
        user.email,
        "Product Added To Cart",
        f"Product: {product.name}\nQuantity: {cart.quantity}\nPrice: {product.price}"
    )

    return {
        "message": "Added To Cart Successfully",
        "cart_id": cart.id,
        "product_name": product.name,
        "quantity": cart.quantity
    }


@router.get("/cart")
def view_cart(db: Session = Depends(get_db), user=Depends(customer_only)):

    carts = db.query(Cart).filter(Cart.user_id == user.id).all()

    result = []

    for cart in carts:
        product = db.query(Product).filter(Product.id == cart.product_id).first()

        result.append({
            "cart_id": cart.id,
            "product_name": product.name if product else None,
            "price": product.price if product else None,
            "quantity": cart.quantity
        })

    return result


@router.delete("/cart/{cart_id}")
def delete_cart(cart_id: int, db: Session = Depends(get_db), user=Depends(customer_only)):

    cart = db.query(Cart).filter(
        Cart.id == cart_id,
        Cart.user_id == user.id
    ).first()

    if not cart:
        raise HTTPException(404, "Cart Not Found")

    product = db.query(Product).filter(Product.id == cart.product_id).first()
    product_name = product.name if product else "Product"

    db.delete(cart)
    db.commit()

    send_email(
        user.email,
        "Cart Item Deleted",
        f"{product_name} has been removed from your cart."
    )

    return {"message": "Cart Deleted Successfully"}


@router.post("/orders")
def save_order(data: CartData, db: Session = Depends(get_db), user=Depends(customer_only)):

    product = db.query(Product).filter(Product.id == data.product_id).first()

    if not product:
        raise HTTPException(404, "Product Not Found")

    if product.quantity < data.quantity:
        raise HTTPException(400, "Insufficient Stock")

    now = datetime.now()

    order = Order(
        user_id=user.id,
        product_id=product.id,
        quantity=data.quantity,
        total_price=product.price * data.quantity,
        order_date=now,
        delivery_date=now + timedelta(days=5)
    )

    product.quantity -= data.quantity

    db.add(order)
    db.commit()
    db.refresh(order)

    send_email(
        user.email,
        "Order Placed Successfully",
        f"Order ID: {order.id}\n"
        f"Product: {product.name}\n"
        f"Quantity: {order.quantity}\n"
        f"Total Price: {order.total_price}\n"
        f"Delivery Date: {order.delivery_date}"
    )

    admins = db.query(User).filter(User.role == "admin").all()

    for admin in admins:
        send_email(
            admin.email,
            "New Order Received",
            f"Customer: {user.email}\n"
            f"Order ID: {order.id}\n"
            f"Product: {product.name}\n"
            f"Quantity: {order.quantity}\n"
            f"Total Price: {order.total_price}"
        )

    return {
        "message": "Order Saved Successfully",
        "order_id": order.id,
        "product_name": product.name,
        "quantity": order.quantity,
        "total_price": order.total_price,
        "order_date": order.order_date,
        "delivery_date": order.delivery_date
    }


@router.get("/orders")
def view_orders(db: Session = Depends(get_db), user=Depends(customer_only)):
    return db.query(Order).filter(Order.user_id == user.id).all()


@router.delete("/orders/{order_id}")
def delete_order(order_id: int, db: Session = Depends(get_db), user=Depends(customer_only)):

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.user_id == user.id
    ).first()

    if not order:
        raise HTTPException(404, "Order Not Found")

    product = db.query(Product).filter(Product.id == order.product_id).first()
    product_name = product.name if product else "Product"

    if product:
        product.quantity += order.quantity

    db.delete(order)
    db.commit()

    send_email(
        user.email,
        "Order Deleted",
        f"Order ID: {order.id}\nProduct: {product_name}"
    )

    admins = db.query(User).filter(User.role == "admin").all()

    for admin in admins:
        send_email(
            admin.email,
            "Order Deleted",
            f"Customer: {user.email}\n"
            f"Order ID: {order.id}\n"
            f"Product: {product_name}"
        )

    return {"message": "Order Deleted Successfully"}
