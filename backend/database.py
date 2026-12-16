import os
import csv

from datetime import datetime

from sqlalchemy import *
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy import DateTime
from datetime import datetime

# DATABASE

os.makedirs("data", exist_ok=True)

engine = create_engine(
    "sqlite:///./data/Retail_sales.db",
    connect_args={"check_same_thread": False}
)

SessionLocal = sessionmaker(bind=engine)

Base = declarative_base()


# DATABASE CONNECTION

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# USER

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True)
    role = Column(String)
    otp = Column(String)
    otp_expiry = Column(DateTime)


# PRODUCT

class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    description = Column(String)
    price = Column(Float)
    quantity = Column(Integer, default=10)


# CART

class Cart(Base):
    __tablename__ = "carts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer)


# ORDER

class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    product_id = Column(Integer, ForeignKey("products.id"))
    quantity = Column(Integer)
    total_price = Column(Float)
    order_date = Column(DateTime, default=datetime.now)
    delivery_date = Column(DateTime)


# ML RESULT

class MLResult(Base):
    __tablename__ = "ml_results"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"))
    total_records = Column(Integer)
    results = Column(Text)
    created_at = Column(DateTime, default=datetime.now)


# LLM RESULT
class LLMRunResult(Base):
    __tablename__ = "llm_run_results"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, nullable=False, index=True)
    product_name = Column(String, nullable=False)

    input_text = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)

    model_name = Column(String, nullable=False)

    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)

    attention_layers = Column(Integer, default=0)
    model_parameters = Column(Integer, default=0)

    kv_cache_used = Column(Boolean, default=False)

    perplexity = Column(Float, nullable=True)
    tokens_per_second = Column(Float, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

# RAG RESULT

class RAGRunResult(Base):
    __tablename__ = "rag_run_results"

    id = Column(Integer, primary_key=True, index=True)

    product_id = Column(Integer, nullable=False, index=True)
    product_name = Column(String, nullable=False)

    query = Column(Text, nullable=False)
    retrieved_context = Column(Text, nullable=True)
    results_json = Column(Text, nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)

# DEVICE TOKEN

class DeviceToken(Base):
    __tablename__ = "device_tokens"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    token = Column(String, unique=True)


# COMMENTS

class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    comment_text = Column(Text)
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)


# CREATE TABLES

Base.metadata.create_all(bind=engine)


# CSV IMPORT

def import_sales_csv(file_path):

    db = SessionLocal()

    try:
        with open(file_path, "r", encoding="utf-8") as file:

            reader = csv.DictReader(file)

            for row in reader:

                order = Order(
                    user_id=int(row["user_id"]),
                    product_id=int(row["product_id"]),
                    quantity=int(row["quantity"]),
                    total_price=float(row["total_price"]),
                    order_date=datetime.fromisoformat(row["order_date"]),
                    delivery_date=datetime.fromisoformat(row["delivery_date"])
                )

                db.add(order)

            db.commit()

            print("Sales Imported Successfully")

    except Exception as e:
        db.rollback()
        print("Error:", e)

    finally:
        db.close()