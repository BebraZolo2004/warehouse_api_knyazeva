
from fastapi import FastAPI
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
