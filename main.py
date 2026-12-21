
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel

app = FastAPI(
    title="Warehouse API",
    description="API для управления товарами на складе",
    version="1.0.0"
)


# Модель товара
class Product(BaseModel):
    name: str
    article: str
    quantity: int


# Временное хранилище товаров
products = {}
next_id = 1


# Проверка работоспособности сервера
@app.get("/health")
def health_check():
    return {"status": "ok"}


# Получение списка товаров
@app.get("/api/products")
def get_products():
    return list(products.values())


# Получение одного товара по ID
@app.get("/api/products/{product_id}")
def get_product(product_id: int):
    if product_id not in products:
        return {"error": "Товар не найден"}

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

    for field, value in product.items():
        if field not in allowed_fields:
            raise HTTPException(status_code=400, detail="Неизвестное поле")

        if field in ("name", "article"):
            if not isinstance(value, str) or not value.strip():
                raise HTTPException(status_code=400, detail="Поле не может быть пустым")

        if field == "quantity":
            if type(value) is not int or value < 0:
                raise HTTPException(status_code=400, detail="Количество должно быть неотрицательным целым числом")

        products[product_id][field] = value

    return products[product_id]


# Удаление товара
@app.delete("/api/products/{product_id}", status_code=204)
def delete_product(product_id: int):
    if product_id not in products:
        raise HTTPException(status_code=404, detail="Товар не найден")

    del products[product_id]

    return Response(status_code=204)