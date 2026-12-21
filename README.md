# Склад

## Запуск

```bash
pip install -r requirements.txt
```

Создать файл `.env` на основе `.env.example`:

```env
DATABASE_URL=sqlite:///./warehouse.db
```

Выполнить миграции и заполнить базу:

```bash
alembic upgrade head
python seed.py
```

Запустить сервер:

```bash
python -m uvicorn main:app --reload --port 8000
```

Сервис слушает [http://localhost:8000](http://localhost:8000).

## Эндпоинты

| **Метод** | **Путь** | **Описание** |
|---|---|---|
| GET | /health | проверка работоспособности |
| POST | /api/products | создать товар |
| GET | /api/products | список товаров (limit, offset, article, q) |
| GET | /api/products/{id} | получить товар |
| PATCH | /api/products/{id} | обновить товар |
| DELETE | /api/products/{id} | удалить товар |
| POST | /api/products/{id}/movements | создать движение товара |
| GET | /api/products/{id}/movements | список движений товара |
| GET | /api/stats/products | статистика остатков |

## ER-диаграмма

```mermaid
erDiagram
    products ||--o{ stock_movements : "имеет"
    products {
        int id PK
        string name
        string article
        int quantity
    }
    stock_movements {
        int id PK
        int product_id FK
        string movement_type
        int quantity
        datetime created_at
    }
```

## Миграции и тестовые данные

Используется Alembic.

```bash
alembic upgrade head
alembic current
alembic history
```

Миграции:
- `create_products_and_stock_movements` — создание таблиц и связей.
- `add_index_to_product_article` — создание индекса по артикулу.

Заполнение пустой базы тестовыми данными:

```bash
python seed.py
```

## Индекс и EXPLAIN

На поле `products.article` создан индекс (`index=True` в модели `models.py`).

Проверка использования индекса:

```sql
EXPLAIN QUERY PLAN
SELECT * FROM products WHERE article = 'PERSIST-TEST';
```

Результат:

```text
SEARCH products USING INDEX ix_products_article (article=?)
```

## Поиск

Поиск по названию товара выполняется в базе данных через параметр `q`:

```http
GET /api/products?q=Lenovo
```

Поиск регистронезависимый, в том числе для кириллицы.

## Бизнес-правило

Расход товара не может превышать его остаток.

При попытке списать больше доступного количества сервер возвращает `409 Conflict`:

```json
{
  "detail": "Недостаточно товара на складе"
}
```

Проверка остатка и изменение данных выполняются в одной транзакции.

## Статистика

`GET /api/stats/products` возвращает количество товаров и суммарный и средний остаток, сгруппированные по категориям:
- `less_than_10` — остаток меньше 10;
- `10_or_more` — остаток не меньше 10.

Расчёты выполняются запросом к базе данных с использованием `GROUP BY`, `COUNT`, `SUM` и `AVG`.

## Защита данных

Запросы к базе данных выполняются через SQLAlchemy ORM с параметризованными значениями. Пользовательский ввод сохраняется как обычный текст и не исполняется как SQL-код.

Настройки подключения хранятся в `.env`. Файл `.env` не добавляется в репозиторий; для настройки проекта используется `.env.example`.