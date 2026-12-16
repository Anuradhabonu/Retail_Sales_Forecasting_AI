# Retail Sales Forecasting & AI Insights – Backend

## 1. Project Description
This backend is developed using FastAPI. It manages retail products, customers, orders, sales data and AI-based analysis.

## 2. Technologies Used
- Python
- FastAPI
- SQLAlchemy
- SQLite Database
- NumPy
- PyTorch
- Hugging Face Transformers
- Sentence Transformers
- JWT Authentication
- OTP Email Verification

## 3. Backend Architecture Diagram

```mermaid
flowchart TD
    A[Admin / Customer] --> B[FastAPI Backend]

    B --> C[Authentication]
    C --> D[OTP Login]
    C --> E[JWT Token]

    B --> F[Admin API]
    B --> G[Customer API]

    F --> H[Product Management]
    G --> I[Cart and Orders]

    B --> J[Machine Learning]
    B --> K[LLM - Qwen]
    B --> L[RAG System]

    J --> M[ML Results]
    K --> N[LLM Results]
    L --> O[RAG Results]

    H --> P[(SQLite Database)]
    I --> P
    M --> P
    N --> P
    O --> P
```

## 4. Main Modules

### Authentication
- OTP Email Login
- JWT Token Authentication
- Admin and Customer Roles

### Admin Module
- Add Products
- View Products
- Update Products
- Delete Products
- View Orders
- Run ML, LLM and RAG

### Customer Module
- View Products
- Add to Cart
- Place Orders
- View Orders

### Machine Learning Module
- Linear Regression
- Mean Squared Error
- Gradient Descent
- Logistic Regression
- Sigmoid
- Cross Entropy
- Accuracy
- Precision
- Recall
- F1 Score

### LLM Module
- Tokenization
- Attention
- Model Parameters
- KV Cache
- Perplexity
- Throughput

### RAG Module
- Cosine Similarity
- Keyword Scoring
- Reciprocal Rank Fusion
- Vector Index
- Retrieval Utilization

## 5. Database
SQLite is used to store:
- Users
- Products
- Orders
- ML Results
- LLM Results
- RAG Results

