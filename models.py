import sqlalchemy as sq
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


class User(Base):
    __tablename__ = "user"

    id = sq.Column(sq.Integer, primary_key=True)
    cid = sq.Column(sq.BigInteger, nullable=False)

    def __str__(self):
        return f"{self.id} | {self.cid}"


class Word(Base):
    __tablename__ = "word"

    id = sq.Column(sq.Integer, primary_key=True)
    word = sq.Column(sq.String(length=40), nullable=False)
    translate = sq.Column(sq.String(length=40), nullable=False)
    user_id = sq.Column(sq.Integer, sq.ForeignKey("user.id"), nullable=True)

    user = relationship("User", backref="user_words")

    def __str__(self):
        return f'{self.id} | {self.word} | {self.translate} | {self.user_id}'


class RelationUserWord(Base):
    __tablename__ = "relation_user_word"

    id = sq.Column(sq.Integer, primary_key=True)
    user_id = sq.Column(sq.Integer, sq.ForeignKey("user.id"), nullable=False)
    word_id = sq.Column(sq.Integer, sq.ForeignKey("word.id"), nullable=False)

    user = relationship(User, backref="relation_user_word")
    word = relationship(Word, backref="relation_user_word")

    def __str__(self):
        return f"{self.id} | {self.user_id} | {self.word_id}"


def create_tables(engine):
    """
    Создает таблицы в БД.
    """
    # Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)