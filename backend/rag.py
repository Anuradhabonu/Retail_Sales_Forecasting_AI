
import json
import re

import numpy as np

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sentence_transformers import SentenceTransformer

from database import SessionLocal, Product, Order, RAGRunResult
from auth import admin_only, customer_only


router = APIRouter(prefix="/rag", tags=["RAG"])


# EMBEDDING MODEL
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

model = None


def get_model():
    global model

    if model is None:
        model = SentenceTransformer(MODEL_NAME)

    return model


# DATABASE
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# INPUT
class RAGInput(BaseModel):
    query: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)


# KEYWORDS
def keywords(text):
    return set(re.findall(r"\b[a-z0-9]+\b", text.lower()))


# RAG QUERY
@router.post("/query/{product_id}")
def query_rag(
    product_id: int,
    data: RAGInput,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):

    try:
        # PRODUCT
        product = db.query(Product).filter(
            Product.id == product_id
        ).first()

        if not product:
            raise HTTPException(404, "Product not found")

        # ORDERS
        orders = db.query(Order).filter(
            Order.product_id == product_id
        ).all()

        # DOCUMENTS
        documents = [
            {
                "source": "product",
                "text": (
                    f"Product: {product.name}. "
                    f"Description: {product.description or ''}. "
                    f"Price: {product.price}."
                )
            }
        ]

        for order in orders:
            documents.append({
                "source": f"order_{order.id}",
                "text": (
                    f"Product: {product.name}. "
                    f"Quantity: {order.quantity}. "
                    f"Total sales: {order.total_price}."
                )
            })

        # VECTOR INDEX
        embedding_model = get_model()

        texts = [d["text"] for d in documents]

        vectors = embedding_model.encode(
            texts,
            normalize_embeddings=True
        )

        query_vector = embedding_model.encode(
            data.query,
            normalize_embeddings=True
        )

        # COSINE SIMILARITY
        cosine = np.dot(vectors, query_vector)

        # KEYWORD SCORING
        query_words = keywords(data.query)

        keyword_scores = []

        for doc in documents:
            words = keywords(doc["text"])

            score = (
                len(query_words & words) / len(query_words)
                if query_words else 0
            )

            keyword_scores.append(score)

        # RANKING
        vector_rank = np.argsort(cosine)[::-1]
        keyword_rank = np.argsort(keyword_scores)[::-1]

        # RRF
        rrf = {}

        for rank, index in enumerate(vector_rank, 1):
            rrf[index] = rrf.get(index, 0) + 1 / (60 + rank)

        for rank, index in enumerate(keyword_rank, 1):
            rrf[index] = rrf.get(index, 0) + 1 / (60 + rank)

        final_rank = sorted(
            rrf,
            key=lambda i: rrf[i],
            reverse=True
        )

        selected = final_rank[:data.top_k]

        # RETRIEVED DOCUMENTS
        retrieved = []

        for i in selected:
            retrieved.append({
                "source": documents[i]["source"],
                "content": documents[i]["text"],
                "cosine_similarity": round(float(cosine[i]), 4),
                "keyword_score": round(keyword_scores[i], 4),
                "rrf_score": round(rrf[i], 6)
            })

        # CONTEXT
        context = "\n".join(
            item["content"] for item in retrieved
        )

        # RETRIEVAL UTILIZATION
        utilization = (
            len(retrieved) / len(documents) * 100
            if documents else 0
        )

        # RESULTS
        result = {
            "product_id": product.id,
            "product_name": product.name,
            "query": data.query,
            "total_orders": len(orders),

            "vector_index": {
                "documents_indexed": len(documents),
                "model": MODEL_NAME
            },

            "retrieved_documents": retrieved,
            "retrieved_context": context,

            "retrieval_utilization": {
                "documents_retrieved": len(retrieved),
                "coverage_percent": round(utilization, 2),
                "sent_to_llm": False
            },

            "skills_completed": 5
        }

        # SAVE DATABASE
        saved = RAGRunResult(
            product_id=product.id,
            product_name=product.name,
            query=data.query,
            retrieved_context=context,
            results_json=json.dumps(result)
        )

        db.add(saved)
        db.commit()
        db.refresh(saved)

        result["saved_result_id"] = saved.id

        return {
            "status": "success",
            "results": result
        }

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()
        raise HTTPException(500, detail=str(e))


# ADMIN VIEW
@router.get("/admin/view")
def admin_view(
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    return db.query(RAGRunResult).order_by(
        RAGRunResult.id.desc()
    ).all()


# CUSTOMER VIEW
@router.get("/customer/view")
def customer_view(
    db: Session = Depends(get_db),
    user=Depends(customer_only)
):
    return db.query(RAGRunResult).filter(
        RAGRunResult.user_id == user.id
    ).order_by(
        RAGRunResult.id.desc()
    ).all()


# ADMIN DELETE
@router.delete("/admin/delete/{result_id}")
def admin_delete(
    result_id: int,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    result = db.query(RAGRunResult).filter(
        RAGRunResult.id == result_id
    ).first()

    if not result:
        raise HTTPException(404, "RAG result not found")

    db.delete(result)
    db.commit()

    return {
        "message": "RAG result deleted successfully"
    }
