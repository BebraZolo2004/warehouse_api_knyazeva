from fastapi import FastAPI, HTTPException, Request, Query, Depends
from fastapi.responses import Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, StrictInt, StrictStr, Field, ConfigDict, field_validator
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import SessionLocal
from models import ProductDB, StockMovementDB



app = FastAPI(
    title="Warehouse API",
    description="API для управления товарами на складе",
    version="1.0.0"
)


# Логирование каждого HTTP-запроса
import logging
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(message)s"
)

logger = logging.getLogger(__name__)


# Подключение к базе данных
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.perf_counter()

    response = await call_next(request)

    execution_time = (time.perf_counter() - start_time) * 1000

    logger.info(
        "%s %s %s %.2f ms",
        request.method,
        request.url.path,
        response.status_code,
        execution_time
    )

    return response


# Обработка ошибок валидации
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]

    field = str(error["loc"][-1]) if error.get("loc") else "body"
    error_type = error.get("type")

    messages = {
        "name": "Название должно быть непустой строкой",
        "article": "Артикул должен быть непустой строкой",
        "limit": "Лимит должен быть положительным числом",
        "offset": "Смещение должно быть неотрицательным числом"
    }

    if error_type == "json_invalid":
        field = "body"
        message = "Некорректный JSON"

    elif field == "quantity":
        if error_type == "greater_than_equal":
            message = "Количество не может быть отрицательным"
        else:
            message = "Количество должно быть целым числом"

    else:
        message = messages.get(field, "Некорректные данные")

    return JSONResponse(
        status_code=400,
        content={"error": message, "field": field}
    )


# Модель входных данных товара
class Product(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: StrictStr = Field(min_length=1)
    article: StrictStr = Field(min_length=1)
    quantity: StrictInt = Field(ge=0)

    @field_validator("name", "article")
    @classmethod
    def validate_not_empty(cls, value):
        if not value.strip():
            raise ValueError("Поле не может быть пустым")
        return value


# Модель входных данных движения товара
class StockMovementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    movement_type: StrictStr
    quantity: StrictInt = Field(gt=0)

    @field_validator("movement_type")
    @classmethod
    def validate_movement_type(cls, value):
        if value not in ("in", "out"):
            raise ValueError("Тип движения должен быть in или out")
        return value


# Проверка работоспособности сервера
@app.get("/health")
def health_check():
    return {"status": "ok"}


# Получение списка товаров с фильтрацией и пагинацией
@app.get("/api/products")
def get_products(
    limit: int = Query(default=10, ge=1),
    offset: int = Query(default=0, ge=0),
    article: str = None,
    db: Session = Depends(get_db)
):
    query = db.query(ProductDB)

    if article is not None:
        query = query.filter(ProductDB.article == article)

    return query.order_by(ProductDB.id).offset(offset).limit(limit).all()


# Получение одного товара по ID
@app.get("/api/products/{product_id}")
def get_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    return product


# Создание товара
@app.post("/api/products", status_code=201)
def create_product(
    product: Product,
    db: Session = Depends(get_db)
):
    new_product = ProductDB(
        name=product.name,
        article=product.article,
        quantity=product.quantity
    )

    db.add(new_product)

    try:
        db.commit()
        db.refresh(new_product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Товар с таким артикулом уже существует"
        )

    return new_product


# Изменение товара
@app.patch("/api/products/{product_id}")
def update_product(
    product_id: int,
    product: dict,
    db: Session = Depends(get_db)
):
    db_product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if db_product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    allowed_fields = {"name", "article", "quantity"}

    if not product:
        return JSONResponse(
            status_code=400,
            content={"error": "Необходимо указать хотя бы одно поле", "field": "body"}
        )

    for field, value in product.items():
        if field not in allowed_fields:
            return JSONResponse(
                status_code=400,
                content={"error": "Неизвестное поле", "field": field}
            )

        if field in ("name", "article"):
            if not isinstance(value, str) or not value.strip():
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "Поле должно быть непустой строкой",
                        "field": field
                    }
                )

        if field == "quantity":
            if type(value) is not int:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "Количество должно быть целым числом",
                        "field": field
                    }
                )

            if value < 0:
                return JSONResponse(
                    status_code=400,
                    content={
                        "error": "Количество не может быть отрицательным",
                        "field": field
                    }
                )

    for field, value in product.items():
        setattr(db_product, field, value)

    try:
        db.commit()
        db.refresh(db_product)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Товар с таким артикулом уже существует"
        )

    return db_product


# Удаление товара
@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    db.delete(product)
    db.commit()

    return Response(status_code=204)


# Создание движения товара
@app.post("/api/products/{product_id}/movements", status_code=201)
def create_movement(
    product_id: int,
    movement: StockMovementCreate,
    db: Session = Depends(get_db)
):
    product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    if movement.movement_type == "out" and product.quantity < movement.quantity:
        raise HTTPException(
            status_code=409,
            detail="Недостаточно товара на складе"
        )

    if movement.movement_type == "in":
        product.quantity += movement.quantity
    else:
        product.quantity -= movement.quantity

    new_movement = StockMovementDB(
        product_id=product_id,
        movement_type=movement.movement_type,
        quantity=movement.quantity
    )

    db.add(new_movement)

    try:
        db.commit()
        db.refresh(new_movement)
    except Exception:
        db.rollback()
        raise

    return new_movement


# Получение списка движений товара
@app.get("/api/products/{product_id}/movements")
def get_movements(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    return db.query(StockMovementDB).filter(
        StockMovementDB.product_id == product_id
    ).order_by(StockMovementDB.id).all()