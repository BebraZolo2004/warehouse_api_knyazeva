from database import Base, engine
import models


def init_database():
    Base.metadata.create_all(bind=engine)
    print("Таблицы базы данных успешно созданы.")


if __name__ == "__main__":
    init_database()