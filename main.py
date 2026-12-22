from fastapi import FastAPI, HTTPException, Request, Query, Depends
from fastapi.responses import Response, JSONResponse, StreamingResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, StrictInt, StrictStr, Field, ConfigDict, field_validator
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, text, case

from database import SessionLocal
from models import ProductDB, StockMovementDB, UserDB
from auth import router as auth_router, get_current_user
from frontend_setup import setup_frontend

import asyncio
import json
import queue
import threading


import os
import httpx
import redis


redis_client = redis.Redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    decode_responses=True
)

STATS_CACHE_KEY = "warehouse:stats:products"
STATS_CACHE_TTL = 60


def invalidate_stats_cache():
    try:
        redis_client.delete(STATS_CACHE_KEY)
    except redis.RedisError:
        pass


app = FastAPI(
    title="Warehouse API",
    description="API для управления товарами на складе",
    version="1.0.0"
)

app.include_router(auth_router)
# SSE: подписчики для уведомлений об изменениях товаров
event_subscribers = set()
event_subscribers_lock = threading.Lock()



def publish_event(
    event_type: str,
    product_id: int,
    name: str = None,
    article: str = None,
    tag: str = None
):
    event_data = {
        "type": event_type,
        "product_id": product_id,
        "name": name,
        "article": article,
        "tag": tag
    }

    # Надёжная очередь Redis Streams
    try:
        redis_client.xadd(
            "warehouse:events:stream",
            {"data": json.dumps(event_data)}
        )
    except redis.RedisError as error:
        print(f"Ошибка записи события Redis Stream: {error}", flush=True)

    # Существующий Pub/Sub
    try:
        redis_client.publish(
            "warehouse:events",
            json.dumps(event_data)
        )
    except redis.RedisError as error:
        print(f"Ошибка публикации события Redis: {error}", flush=True)

    # Существующие SSE-подписчики
    with event_subscribers_lock:
        subscribers = list(event_subscribers)

    for subscriber in subscribers:
        subscriber.put(json.dumps(event_data))



@app.get("/api/events")
async def events(request: Request):
    client_queue = queue.Queue()

    with event_subscribers_lock:
        event_subscribers.add(client_queue)

    async def event_stream():
        try:
            yield "retry: 3000\n\n"

            while not await request.is_disconnected():
                try:
                    message = await asyncio.to_thread(
                        client_queue.get,
                        True,
                        15
                    )
                    yield f"data: {message}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"
        finally:
            with event_subscribers_lock:
                event_subscribers.discard(client_queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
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


# Проверка прав доступа к товару
def check_product_access(product: ProductDB, current_user: UserDB):
    if product.owner_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Нет доступа к этому товару"
        )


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

    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "object-src 'none'; "
        "base-uri 'self'; "
        "frame-ancestors 'none'"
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
    owner_id: StrictInt | None = None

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
    tag: StrictStr | None = None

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


# Получение списка товаров с фильтрацией, поиском и пагинацией
@app.get("/api/products")
def get_products(
    limit: int = Query(default=10, ge=1),
    offset: int = Query(default=0, ge=0),
    article: str = None,
    q: str = None,
    db: Session = Depends(get_db)
):
    query = db.query(ProductDB)

    # Фильтрация по артикулу
    if article is not None:
        query = query.filter(ProductDB.article == article)

    # Поиск по названию без учёта регистра
    if q is not None:
        search_text = q.strip().casefold()

        if search_text:
            query = query.filter(
                func.unicode_lower(ProductDB.name).contains(search_text)
            )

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
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    new_product = ProductDB(
        name=product.name,
        article=product.article,
        quantity=product.quantity,
        owner_id=current_user.id
    )

    db.add(new_product)

    try:
        db.commit()
        db.refresh(new_product)
        invalidate_stats_cache()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Товар с таким артикулом уже существует"
        )

    publish_event(
        "product_created",
        new_product.id,
        new_product.name,
        new_product.article
    )

    return new_product


# Изменение товара
@app.patch("/api/products/{product_id}")
def update_product(
    product_id: int,
    product: dict,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    db_product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if db_product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    check_product_access(db_product, current_user)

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
        invalidate_stats_cache()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Товар с таким артикулом уже существует"
        )

    publish_event("product_updated", db_product.id)

    return db_product


# Удаление товара
@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    product = db.query(ProductDB).filter(
        ProductDB.id == product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Товар не найден")

    check_product_access(product, current_user)

    db.delete(product)
    db.commit()
    invalidate_stats_cache()

    publish_event("product_deleted", product_id)

    return Response(status_code=204)


# Создание движения товара
@app.post("/api/products/{product_id}/movements", status_code=201)
def create_movement(
    product_id: int,
    movement: StockMovementCreate,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user)
):
    try:
        db.execute(text("BEGIN IMMEDIATE"))

        product = db.query(ProductDB).filter(
            ProductDB.id == product_id
        ).first()

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Товар не найден"
            )

        check_product_access(product, current_user)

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
        db.commit()
        db.refresh(new_movement)
        invalidate_stats_cache()

        report_url = os.getenv(
            "REPORTS_SERVICE_URL",
            "http://reports:8001"
        )

        try:
            httpx.post(
                f"{report_url}/reports/movements",
                json={
                    "product_id": product_id,
                    "movement_type": movement.movement_type,
                    "quantity": movement.quantity,
                    "product_name": product.name,
                    "created_at": new_movement.created_at.isoformat()
                },
                timeout=3.0
            ).raise_for_status()
        except httpx.HTTPError:
            raise HTTPException(
                status_code=503,
                detail="Сервис отчётов временно недоступен"
            )

        publish_event(
            "movement_created",
            product_id,
            tag=movement.tag
        )

        return new_movement

    except Exception:
        db.rollback()
        raise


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


# Статистика товаров по остаткам на складе
@app.get("/api/stats/products")
def get_product_stats(
    response: Response,
    db: Session = Depends(get_db)
):
    # Проверяем наличие статистики в Redis
    try:
        cached_stats = redis_client.get(STATS_CACHE_KEY)

        if cached_stats is not None:
            response.headers["X-Cache"] = "HIT"
            return json.loads(cached_stats)

    except (redis.RedisError, json.JSONDecodeError):
        pass

    # Если кеша нет, получаем данные из базы
    stock_status = case(
        (ProductDB.quantity < 10, "less_than_10"),
        else_="10_or_more"
    ).label("stock_status")

    stats = db.query(
        stock_status,
        func.count(ProductDB.id).label("product_count"),
        func.sum(ProductDB.quantity).label("total_quantity"),
        func.avg(ProductDB.quantity).label("average_quantity")
    ).group_by(stock_status).all()

    result = [
        {
            "stock_status": row.stock_status,
            "product_count": row.product_count,
            "total_quantity": row.total_quantity,
            "average_quantity": row.average_quantity
        }
        for row in stats
    ]

    # Сохраняем результат в Redis на 60 секунд
    try:
        redis_client.setex(
            STATS_CACHE_KEY,
            STATS_CACHE_TTL,
            json.dumps(result)
        )
    except redis.RedisError:
        pass

    response.headers["X-Cache"] = "MISS"
    return result


setup_frontend(app)