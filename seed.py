import os

from dotenv import load_dotenv
from argon2 import PasswordHasher

from database import SessionLocal
from models import ProductDB, StockMovementDB, UserDB


load_dotenv()

password_hasher = PasswordHasher()


def seed_database():
    db = SessionLocal()

    try:
        # Создаём администратора из переменных окружения
        admin_username = os.getenv("ADMIN_USERNAME")
        admin_password = os.getenv("ADMIN_PASSWORD")

        if not admin_username or not admin_password:
            raise RuntimeError(
                "ADMIN_USERNAME и ADMIN_PASSWORD должны быть заданы в .env"
            )

        admin = db.query(UserDB).filter(
            UserDB.username == admin_username
        ).first()

        if admin is None:
            admin = UserDB(
                username=admin_username,
                password_hash=password_hasher.hash(admin_password),
                role="admin"
            )
            db.add(admin)
            db.flush()
            print("Администратор успешно создан.")
        else:
            admin.role = "admin"
            print("Администратор уже существует.")

        # Назначаем администратора владельцем старых товаров без владельца
        db.query(ProductDB).filter(
            ProductDB.owner_id.is_(None)
        ).update(
            {ProductDB.owner_id: admin.id},
            synchronize_session=False
        )

        # Не добавляем данные повторно, если товары уже существуют
        if db.query(ProductDB).count() > 0:
            db.commit()
            print("База данных уже содержит товары. Заполнение не требуется.")
            return

        products = [
            ProductDB(
                name="Ноутбук Lenovo",
                article="NB-001",
                quantity=10,
                owner_id=admin.id
            ),
            ProductDB(
                name="Мышь Logitech",
                article="MS-001",
                quantity=25,
                owner_id=admin.id
            ),
            ProductDB(
                name="Клавиатура HyperX",
                article="KB-001",
                quantity=15,
                owner_id=admin.id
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