
import time
import math
import torch

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from transformers import AutoTokenizer, AutoModelForCausalLM

from database import SessionLocal, Product, Order, LLMRunResult
from auth import admin_only, customer_only

router = APIRouter(prefix="/llm", tags=["LLM"])

MODEL_NAME = "Qwen/Qwen2.5-0.5B-Instruct"

tokenizer = None
model = None


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def load_model():
    global tokenizer, model

    if tokenizer is None:
        tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

    if model is None:
        device = "cuda" if torch.cuda.is_available() else "cpu"

        model = AutoModelForCausalLM.from_pretrained(
            MODEL_NAME,
            torch_dtype=torch.float32,
            attn_implementation="eager"
        )

        model.to(device)
        model.eval()

    return tokenizer, model


class LLMInput(BaseModel):
    input_text: str = Field(min_length=2, max_length=1000)


@router.post("/run/{product_id}")
def run_llm(
    product_id: int,
    data: LLMInput,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    try:
        tok, llm = load_model()

        product = db.query(Product).filter(
            Product.id == product_id
        ).first()

        if not product:
            raise HTTPException(404, "Product not found")

        orders = db.query(Order).filter(
            Order.product_id == product_id
        ).all()

        total_orders = len(orders)
        total_quantity = sum(o.quantity or 0 for o in orders)
        total_sales = sum(float(o.total_price or 0) for o in orders)

        context = f"""
        Product: {product.name}
        Price: {product.price}
        Total Orders: {total_orders}
        Total Quantity: {total_quantity}
        Total Sales: {total_sales}

        Question: {data.input_text}
        """

        prompt = tok.apply_chat_template(
            [
                {"role": "system", "content": "You are a retail sales assistant. Use only the given database information."},
                {"role": "user", "content": context}
            ],
            tokenize=False,
            add_generation_prompt=True
        )

        inputs = tok(prompt, return_tensors="pt").to(llm.device)
        input_tokens = inputs["input_ids"].shape[1]

        start = time.time()

        with torch.inference_mode():

            output = llm(
                **inputs,
                output_attentions=True,
                use_cache=True
            )

            attention_layers = len(output.attentions or [])
            kv_cache_used = output.past_key_values is not None

            generated = llm.generate(
                **inputs,
                max_new_tokens=150,
                do_sample=False,
                use_cache=True,
                pad_token_id=tok.eos_token_id
            )

        generation_time = max(time.time() - start, 0.001)

        answer_ids = generated[0][input_tokens:]
        output_tokens = len(answer_ids)

        answer = tok.decode(
            answer_ids,
            skip_special_tokens=True
        )

        perplexity = None

        if output_tokens > 0:
            labels = generated.clone()
            labels[:, :input_tokens] = -100

            with torch.inference_mode():
                result = llm(
                    input_ids=generated,
                    labels=labels,
                    use_cache=False
                )

            loss = result.loss.item()

            if math.isfinite(loss) and loss < 20:
                perplexity = round(math.exp(loss), 4)

        tokens_per_second = round(
            output_tokens / generation_time, 2
        )

        model_parameters = sum(
            p.numel() for p in llm.parameters()
        )

        record = LLMRunResult(
            product_id=product_id,
            product_name=product.name,
            input_text=data.input_text,
            answer=answer,
            model_name=MODEL_NAME,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            attention_layers=attention_layers,
            model_parameters=model_parameters,
            kv_cache_used=kv_cache_used,
            perplexity=perplexity,
            tokens_per_second=tokens_per_second
        )

        db.add(record)
        db.commit()
        db.refresh(record)

        return {
            "status": "success",
            "answer": answer,
            "llm_skills": {
                "tokenization": input_tokens,
                "attention": attention_layers,
                "model_weights": model_parameters,
                "kv_cache": kv_cache_used,
                "perplexity": perplexity,
                "throughput": tokens_per_second
            },
            "database_data": {
                "total_orders": total_orders,
                "total_quantity": total_quantity,
                "total_sales": total_sales
            },
            "saved_result_id": record.id
        }

    except HTTPException:
        raise

    except Exception as e:
        db.rollback()
        raise HTTPException(500, detail=str(e))


@router.get("/admin/view")
def admin_view_llm(
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    return db.query(LLMRunResult).order_by(
        LLMRunResult.id.desc()
    ).all()


@router.get("/customer/view")
def customer_view_llm(
    db: Session = Depends(get_db),
    user=Depends(customer_only)
):
    return db.query(LLMRunResult).filter(
        LLMRunResult.user_id == user.id
    ).order_by(
        LLMRunResult.id.desc()
    ).all()


@router.delete("/admin/delete/{result_id}")
def admin_delete_llm(
    result_id: int,
    db: Session = Depends(get_db),
    user=Depends(admin_only)
):
    result = db.query(LLMRunResult).filter(
        LLMRunResult.id == result_id
    ).first()

    if not result:
        raise HTTPException(404, "LLM result not found")

    db.delete(result)
    db.commit()

    return {
        "status": "success",
        "message": "LLM result deleted successfully"
    }