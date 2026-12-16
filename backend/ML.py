import json
import numpy as np

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessionLocal, Product, Order, MLResult
from auth import admin_only, customer_only


router = APIRouter(prefix="/ml", tags=["ML"])


# DATABASE
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# CLEAN NAN
def clean(data):

    if isinstance(data, dict):
        return {k: clean(v) for k, v in data.items()}

    if isinstance(data, list):
        return [clean(v) for v in data]

    if isinstance(data, (float, np.floating)):
        return float(data) if np.isfinite(data) else 0.0

    if isinstance(data, np.integer):
        return int(data)

    return data


# ML 10 SKILLS
def train_ml(product, records):

    if len(records) < 2:
        raise HTTPException(400, "Minimum 2 orders required")

    X = np.array([
        [r.quantity, r.total_price / r.quantity]
        for r in records
    ], dtype=float)

    y = np.array([
        r.total_price for r in records
    ], dtype=float)

    if not np.isfinite(X).all() or not np.isfinite(y).all():
        raise HTTPException(400, "Invalid sales data")

    # SCALE
    xm = X.mean(axis=0)
    xs = X.std(axis=0)
    xs[xs == 0] = 1

    Xs = (X - xm) / xs

    ym = y.mean()
    ys = y.std() or 1

    Y = (y - ym) / ys

    # 1. LINEAR REGRESSION
    X1 = np.column_stack([np.ones(len(X)), X])
    coef = np.linalg.lstsq(X1, y, rcond=None)[0]
    pred = X1 @ coef

    # 2. MSE
    mse = np.mean((y - pred) ** 2)

    # 3. GRADIENT DESCENT
    Xg = np.column_stack([np.ones(len(Xs)), Xs])
    w = np.zeros(Xg.shape[1])

    for _ in range(1000):
        error = Xg @ w - Y
        w -= 0.01 * (Xg.T @ error) / len(y)

    gd_pred = Xg @ w
    gd_mse = np.mean((Y - gd_pred) ** 2)

    # LABELS
    labels = (y >= np.median(y)).astype(int)

    if len(np.unique(labels)) < 2:
        labels = np.zeros(len(y), dtype=int)
        labels[np.argmax(y)] = 1

    # 5. SIGMOID
    def sigmoid(z):
        z = np.clip(z, -500, 500)
        return 1 / (1 + np.exp(-z))

    # 4. LOGISTIC REGRESSION
    weights = np.zeros(Xg.shape[1])

    for _ in range(1000):
        p = sigmoid(Xg @ weights)
        weights -= 0.1 * (Xg.T @ (p - labels)) / len(y)

    probabilities = sigmoid(Xg @ weights)

    # 6. CROSS ENTROPY
    p = np.clip(probabilities, 1e-10, 1 - 1e-10)

    cross_entropy = -np.mean(
        labels * np.log(p) +
        (1 - labels) * np.log(1 - p)
    )

    actual = labels
    predicted = (probabilities >= 0.5).astype(int)

    # 7. ACCURACY
    accuracy = np.mean(actual == predicted)

    tp = np.sum((actual == 1) & (predicted == 1))
    fp = np.sum((actual == 0) & (predicted == 1))
    fn = np.sum((actual == 1) & (predicted == 0))

    # 8. PRECISION
    precision = tp / (tp + fp) if tp + fp else 0

    # 9. RECALL
    recall = tp / (tp + fn) if tp + fn else 0

    # 10. F1 SCORE
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision + recall else 0
    )

    return clean({

        "product_id": product.id,
        "product_name": product.name,
        "total_records": len(records),

        "linear_regression": {
            "coefficients": coef[1:].tolist(),
            "intercept": coef[0]
        },

        "mse": mse,

        "gradient_descent": {
            "iterations": 1000,
            "weights": w.tolist(),
            "mse": gd_mse
        },

        "logistic_regression": {
            "coefficients": weights[1:].tolist(),
            "intercept": weights[0]
        },

        "sigmoid": probabilities.tolist(),
        "cross_entropy": cross_entropy,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1_score": f1

    })


# ADMIN - ADD / TRAIN
@router.post("/train/{product_id}")
def add_ml(
    product_id: int,
    db: Session = Depends(get_db),
    admin=Depends(admin_only)
):

    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(404, "Product not found")

    records = db.query(Order).filter(
        Order.product_id == product_id,
        Order.quantity > 0,
        Order.total_price.isnot(None)
    ).all()

    result = train_ml(product, records)

    try:
        new_result = MLResult(
            product_id=product_id,
            total_records=len(records),
            results=json.dumps(result, allow_nan=False)
        )

        db.add(new_result)
        db.commit()
        db.refresh(new_result)

    except Exception:
        db.rollback()
        raise HTTPException(500, "ML save failed")

    return {
        "message": "ML Training Successful",
        "training_id": new_result.id,
        "product_id": product.id,
        "product_name": product.name,
        "total_records": len(records),
        "skills_completed": 10,
        "results": result
    }


# COMMON VIEW
def view_results(db):

    results = db.query(MLResult).order_by(
        MLResult.id.desc()
    ).all()

    data = []

    for r in results:
        try:
            result = json.loads(r.results) if r.results else {}
            result = clean(result)
        except (ValueError, TypeError):
            result = {}

        data.append({
            "training_id": r.id,
            "product_id": r.product_id,
            "total_records": r.total_records,
            "results": result
        })

    return data


# ADMIN - VIEW
@router.get("/admin/results")
def admin_view(
    db: Session = Depends(get_db),
    admin=Depends(admin_only)
):
    return view_results(db)


# CUSTOMER - VIEW ONLY
@router.get("/customer/results")
def customer_view(
    db: Session = Depends(get_db),
    customer=Depends(customer_only)
):
    return view_results(db)


# ADMIN - DELETE
@router.delete("/delete/{training_id}")
def delete_ml(
    training_id: int,
    db: Session = Depends(get_db),
    admin=Depends(admin_only)
):

    result = db.query(MLResult).filter(
        MLResult.id == training_id
    ).first()

    if not result:
        raise HTTPException(404, "ML Result not found")

    db.delete(result)
    db.commit()

    return {
        "message": "ML Result Deleted Successfully",
        "training_id": training_id
    } 