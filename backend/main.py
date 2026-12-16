from fastapi import FastAPI

from database import Base, engine

from auth import router as auth_router
from admin import router as admin_router
from customer import router as customer_router
from ML import router as ML_router
from llm import router as llm_router
from rag import router as rag_router
from comments import router as comments_router


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Retail Sales Forecasting & AI Insights",
    description="Retail Management with ML, LLM and RAG",
    version="1.0.0"
)


app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(customer_router)
app.include_router(ML_router)
app.include_router(llm_router)
app.include_router(rag_router)
app.include_router(comments_router)


@app.get("/")
def home():

    return {
        "message": "Retail Sales Forecasting AI Running Successfully"
    }


@app.get("/health")
def health():

    return {
        "status": "Running"
    }