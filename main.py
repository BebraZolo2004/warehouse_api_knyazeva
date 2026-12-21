from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import Response, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, StrictInt, StrictStr, Field, ConfigDict, field_validator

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


# Модель товара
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


# Временное хранилище товаров
products = {}
next_id = 1


# Проверка работоспособности сервера
@app.get("/health")
def health_check():
    return {"status": "ok"}


# Получение списка товаров с фильтрацией и пагинацией
@app.get("/api/products")
def get_products(
    limit: int = Query(default=10, ge=1),
    offset: int = Query(default=0, ge=0),
    article: str = None
):
    result = list(products.values())

    if article is not None:
        result = [
            product for product in result
            if product["article"] == article
        ]

    return result[offset:offset + limit]


# Получение одного товара по ID
@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    if product_id not in products:
        raise HTTPException(status_code=404, detail="Товар не найден")

    return products[product_id]


# Создание товара
@app.post("/api/products", status_code=201)
def create_product(product: Product):
    global next_id

    new_product = {
        "id": next_id,
        "name": product.name,
        "article": product.article,
        "quantity": product.quantity
    }

    products[next_id] = new_product
    next_id += 1

    return new_product


# Изменение товара
@app.patch("/api/products/{product_id}")
def update_product(product_id: int, product: dict):
    if product_id not in products:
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

    products[product_id].update(product)

    return products[product_id]


# Удаление товара
@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(product_id: int):
    if product_id not in products:
        raise HTTPException(status_code=404, detail="Товар не найден")

    del products[product_id]

    return Response(status_code=204)