from database import SessionLocal
from models import ProductDB, StockMovementDB


def seed_database():
    db = SessionLocal()

    try:
        # Не добавляем данные повторно, если товары уже существуют
        if db.query(ProductDB).count() > 0:
            print("База данных уже содержит товары. Заполнение не требуется.")
            return

        products = [
            ProductDB(
                name="Ноутбук Lenovo",
                article="NB-001",
                quantity=10
            ),
            ProductDB(
                name="Мышь Logitech",
                article="MS-001",
                quantity=25
            ),
            ProductDB(
                name="Клавиатура HyperX",
                article="KB-001",
                quantity=15
            )
        ]

        db.add_all(products)
        db.flush()

        movements = [
            StockMovementDB(
                product_id=products[0].id,
                movement_type="in",
                quantity=10
            ),
            StockMovementDB(
                product_id=products[1].id,
                movement_type="in",
                quantity=25
            ),
            StockMovementDB(
                product_id=products[2].id,
                movement_type="in",
                quantity=15
            )
        ]

        db.add_all(movements)
        db.commit()

        print("База данных успешно заполнена тестовыми данными.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()