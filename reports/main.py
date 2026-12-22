from fastapi import FastAPI
from pydantic import BaseModel
from datetime import datetime


app = FastAPI(title="Warehouse Reports Service")


class MovementReport(BaseModel):
    product_id: int
    movement_type: str
    quantity: int
    product_name: str
    created_at: datetime


@app.post("/reports/movements", status_code=201)
def create_movement_report(report: MovementReport):
    print(
        f"Отчёт о движении товара: "
        f"ID={report.product_id}, "
        f"название={report.product_name}, "
        f"тип={report.movement_type}, "
        f"количество={report.quantity}",
        flush=True
    )

    return {
        "status": "success",
        "message": "Отчёт о движении товара принят",
        "product_id": report.product_id
    }


@app.get("/health")
def health():
    return {"status": "ok"}