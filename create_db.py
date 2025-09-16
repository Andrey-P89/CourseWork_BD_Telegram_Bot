import os

import sqlalchemy
from dotenv import load_dotenv
from sqlalchemy.orm import sessionmaker

from models import create_tables, Word


load_dotenv()
LOGIN = os.getenv('LOGIN')
PASSWORD = os.getenv('PASSWORD')
HOST = os.getenv('HOST')
PORT = os.getenv('PORT')
DB_NAME = os.getenv('DB_NAME')

DSN = f'postgresql://{LOGIN}:{PASSWORD}@{HOST}:{PORT}/{DB_NAME}'


def create_db(engine):
    """
    Добавляет дефолтные слова в БД, если их нет.
    """
    default_words = (
        ("He", "Он"),
        ("She", "Она"),
        ("You", "Ты"),
        ("Cat", "Кот"),
        ("Dog", "Собака"),
        ("Black", "Черный"),
        ("Green", "Зеленый"),
        ("White", "Белый"),
        ("Gray", "Серый"),
        ("Yellow", "Желтый")
    )
    create_tables(engine)

    for word, translate in default_words:
        exists = (
            session.query(Word)
            .filter_by(word=word, translate=translate, user_id=None)
            .first()
        )
        if not exists:
            session.add(Word(word=word, translate=translate))
    session.commit()
    session.close()


engine = sqlalchemy.create_engine(DSN)
Session = sessionmaker(bind=engine)
session = Session()

create_db(engine)

session.close()