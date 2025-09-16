import os
import random

import telebot
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv
from telebot import types, custom_filters
from telebot.storage import StateMemoryStorage
from telebot.handler_backends import State, StatesGroup

from create_db import engine
from models import Word, User, RelationUserWord


print('Start telegram bot...')

load_dotenv()
TOKEN = os.getenv('TOKEN')

state_storage = StateMemoryStorage()
bot = telebot.TeleBot(TOKEN, state_storage=state_storage)

known_users = []
user_step = {}
buttons = []


def show_hint(*lines):
    """
    Перевод строки в тексте ответа
    """
    return '\n'.join(lines)


def show_target(data):
    """
    Вывод в ТГ слова и перевода к нему
    """
    return f"{data['target_word']} ➡️ {data['translate_word']}"


def user_list(engine):
    """
    Создает список всех пользователей
    """
    session = (sessionmaker(bind=engine))()
    users = session.query(User).all()
    users = [user.cid for user in users]
    session.close()
    return users


def add_users(engine, user_id):
    """
    Добавляет пользователя в БД
    """
    session = (sessionmaker(bind=engine))()
    session.add(User(cid=user_id))
    session.commit()
    session.close()
    return


def get_id_user(engine, cid_user):
    """
    Поиск пользователя по id-телеграмм. Возвращает id пользователя из БД
    """
    session = (sessionmaker(bind=engine))()
    id_user = session.query(User.id).filter(User.cid == cid_user).first()
    session.close()
    return id_user[0]


def add_default_words(engine, user_id):
    """
    Добавляет дефолтные слова в БД. Не имеют привязки к пользователю-создателю.
    """
    session = (sessionmaker(bind=engine))()
    default_words = session.query(Word.id).filter(Word.user_id.is_(None)).all()
    for word in default_words:
        session.add(RelationUserWord(user_id=user_id, word_id=word[0]))
    session.commit()
    session.close()


def get_words(engine, user_id):
    """
    Поиск всех слов, которые привязаны к пользователю.
    """
    session = (sessionmaker(bind=engine))()
    subq = session.query(RelationUserWord).join(User).filter(User.cid == user_id).subquery()
    result = (
        session.query(Word.word, Word.translate)
        .join(subq, Word.id == subq.c.word_id).all()
    )
    return result


def add_words_db(engine, cid, target_word, translate_word):
    """
    Добавляет слово в БД, если его нет в БД. Добавляет привязку слова к пользователю.
    """
    user_id = get_id_user(engine, cid)
    session = (sessionmaker(bind=engine))()

    check_availability = (
        session.query(Word)
        .join(RelationUserWord, Word.id == RelationUserWord.word_id)
        .filter(RelationUserWord.user_id == user_id)
        .filter(Word.word == translate_word, Word.translate == target_word)
        .first()
    )
    if check_availability:
        session.close()
        print(f'Слово уже есть')
        return

    word_add = Word(user_id=user_id, word=translate_word, translate=target_word)
    session.add(word_add)
    session.commit()

    relationuserword_add = RelationUserWord(user_id=user_id, word_id = word_add.id)
    session.add(relationuserword_add)
    session.commit()
    session.close()


def delete_word_db(engine, cid, word):
    """
    Удаляет слово и привязку слова к пользователю из БД, если оно привязано к пользователю.
    Если слово дефолтное, то удаляет только привязку.

    """
    session = (sessionmaker(bind=engine))()
    id_user = session.query(User.id).filter(User.cid == cid).first()[0]
    deleting_word = session.query(Word.user_id, Word.id).filter(Word.translate == word).first()
    if id_user == deleting_word[0]:
        (
            session.query(RelationUserWord).filter(RelationUserWord.user_id == id_user,
            RelationUserWord.word_id == deleting_word[1]).delete()
        )
        session.query(Word).filter(Word.id == deleting_word[1]).delete()
    else:
        (
            session.query(RelationUserWord).filter(RelationUserWord.user_id == id_user,
            RelationUserWord.word_id == deleting_word[1]).delete()
        )
    session.commit()
    session.close()


class Command:
    ADD_WORD = 'Добавить слово ➕'
    DELETE_WORD = 'Удалить слово❌'
    NEXT = 'Дальше ⏭'
    GO = 'Поехали!'


class MyStates(StatesGroup):
    target_word = State()
    translate_word = State()
    another_words = State()


def get_user_step(cid):
    """
    Определяет, на каком шаге находится пользователь.
    """
    if cid in user_step:
        return user_step
    else:
        known_users.append(cid)
        user_step[cid] = 0
        print("New user detected, who hasn't used \"/start\" yet")
        return 0


welcome_text = (
    "Давай попрактикуемся в английском языке.\n\n"
    "Тренировки можешь проходить в удобном для себя темпе.\n"
    "У тебя есть возможность использовать тренажёр, как конструктор, "
    "и собирать свою собственную базу для обучения.\n\n"
    "Для этого воспользуйся инструментами:\n"
    "- добавить слово ➕,\n"
    "- удалить слово ❌.\n\n"
    "Ну что, начнём ⬇️?"
)


@bot.message_handler(commands=['start'])
def start_message(message):
    """
    Выводит приветствие, проверяет наличие пользователя в БД.
    Добавляет пользователя в БД, добавляет дефолтные слова в БД.
    """
    accept_user = user_list(engine)
    cid = message.chat.id
    if cid not in accept_user:
        add_users(engine, cid)
        id_user = get_id_user(engine, cid)
        add_default_words(engine, id_user)

    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    begin = types.KeyboardButton(Command.GO)
    markup.add(begin)
    bot.send_message(message.chat.id, text=f"Привет, \
    {message.from_user.first_name}!\n\n{welcome_text}", reply_markup=markup)


@bot.message_handler(func=lambda message: message.text == Command.GO)
def begin_cards(message):
    create_cards(message)


@bot.message_handler(commands=['cards'])
def create_cards(message):
    """
    Создает пару "Слово" - "Перевод", добавляет клавиатуру.
    """
    cid = message.chat.id
    if cid not in known_users:
        known_users.append(cid)
        user_step[cid] = 0
    markup = types.ReplyKeyboardMarkup(row_width=2)

    global buttons
    buttons = []
    random_word_translate = random.sample(get_words(engine, cid), 4)
    word_translate = random_word_translate[0]
    target_word = word_translate[0]
    translate = word_translate[1]
    target_word_btn = types.KeyboardButton(target_word)
    buttons.append(target_word_btn)
    others = [word[0] for word in random_word_translate[1:]]
    other_words_btns = [types.KeyboardButton(word) for word in others]
    buttons.extend(other_words_btns)
    random.shuffle(buttons)
    next_btn = types.KeyboardButton(Command.NEXT)
    add_word_btn = types.KeyboardButton(Command.ADD_WORD)
    delete_word_btn = types.KeyboardButton(Command.DELETE_WORD)
    buttons.extend([next_btn, add_word_btn, delete_word_btn])

    markup.add(*buttons)

    greeting = f"Выбери перевод слова:\n🇷🇺 {translate}"
    bot.send_message(message.chat.id, greeting, reply_markup=markup)
    bot.set_state(message.from_user.id, MyStates.target_word, message.chat.id)
    with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
        data['target_word'] = target_word
        data['translate_word'] = translate
        data['other_words'] = others


@bot.message_handler(func=lambda message: message.text == Command.NEXT)
def next_cards(message):
    create_cards(message)


@bot.message_handler(func=lambda message: message.text == Command.ADD_WORD)
def add_word(message):
    """
    Добавляет слово в БД
    """
    cid = message.chat.id
    user_step[cid] = 1
    bot.send_message(cid, "Введите слово на русском:")
    bot.set_state(message.from_user.id, MyStates.translate_word, message.chat.id)

@bot.message_handler(func=lambda message: message.text == Command.DELETE_WORD)
def delete_word(message):
    """
    Удаляет слово из БД
    """
    cid = message.chat.id
    with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
        print('Удаление', message.chat.id, data['translate_word'])  # удалить из БД
        delete_word_db(engine, cid, data['translate_word'])
        bot.send_message(message.chat.id, 'Слово удалено')


@bot.message_handler(func=lambda message: True, content_types=["text"])
def message_reply(message):
    """
    Формирует ответ пользователю после выбора слова и при добавлении нового слова
    """
    text = message.text
    markup = types.ReplyKeyboardMarkup(row_width=2)
    cid = message.chat.id
    get_user_step(cid)
    if user_step[cid] == 0:
        with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
            target_word = data['target_word']
            if text == target_word:
                hint = show_target(data)
                hint_text = ['Отлично!❤', hint]
                hint = show_hint(*hint_text)
            else:
                for btn in buttons:
                    if btn.text == text:
                        btn.text = text + '❌'
                        break
                hint = show_hint(
                    "Допущена ошибка!",
                    f"Попробуй ещё раз вспомнить слово 🇷🇺{data['translate_word']}",
                )
        markup.add(*buttons)
        bot.send_message(message.chat.id, hint, reply_markup=markup)
    elif user_step[cid] == 1:
        with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
            data['target_word'] = text
            bot.send_message(cid, "Введите перевод слова на английском:")
            bot.set_state(message.from_user.id, MyStates.translate_word, message.chat.id)
            user_step[cid] = 2
    elif user_step[cid] == 2:
        with bot.retrieve_data(message.from_user.id, message.chat.id) as data:
            data['translate_word'] = text
            add_words_db(engine, cid, data['target_word'], data['translate_word'])
            bot.send_message(cid, 'Слово добавлено')
            user_step[cid] = 0
            create_cards(message)


bot.add_custom_filter(custom_filters.StateFilter(bot))

bot.polling()