import json
import os
from datetime import date, datetime, time as dtime
from pathlib import Path

from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
)


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "birthdays.json"


def load_data() -> dict:
    if not DATA_FILE.exists():
        return {}
    try:
        with DATA_FILE.open("r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        # If file is broken, start from empty
        return {}


def save_data(data: dict) -> None:
    with DATA_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def parse_birth_date(date_str: str) -> date:
    return datetime.strptime(date_str, "%d.%m.%Y").date()


def next_birthday_info(birth_date: date, today: date):
    this_year_birthday = date(today.year, birth_date.month, birth_date.day)
    if this_year_birthday < today:
        next_bd = date(today.year + 1, birth_date.month, birth_date.day)
    else:
        next_bd = this_year_birthday
    age = next_bd.year - birth_date.year
    days_left = (next_bd - today).days
    return next_bd, age, days_left


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    text = (
        "Привет! Я бот для напоминаний о днях рождения.\n\n"
        "Доступные команды:\n"
        "/add_date 01.01.2000 Иванов Иван — добавить дату рождения.\n"
        "/list — показать ближайшие дни рождения.\n\n"
        "Я также буду автоматически напоминать за 10, 5 и 1 день до дня рождения "
        "и поздравлять в сам день рождения."
    )
    await update.message.reply_text(text)


async def add_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not context.args or len(context.args) < 2:
        await update.message.reply_text(
            "Использование: /add_date 01.01.2000 Иванов Иван"
        )
        return

    raw_date = context.args[0]
    name = " ".join(context.args[1:])

    try:
        birth_date = parse_birth_date(raw_date)
    except ValueError:
        await update.message.reply_text(
            "Неверный формат даты. Используйте формат ДД.ММ.ГГГГ, например 01.01.2000."
        )
        return

    chat_id = str(update.effective_chat.id)
    data = load_data()
    people = data.get(chat_id, [])

    person = {
        "name": name,
        "date": birth_date.strftime("%Y-%m-%d"),  # для удобства вычислений
    }
    people.append(person)
    data[chat_id] = people
    save_data(data)

    await update.message.reply_text(
        f"Сохранил день рождения {name} — {raw_date}."
    )


async def list_birthdays(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = str(update.effective_chat.id)
    data = load_data()
    people = data.get(chat_id, [])

    if not people:
        await update.message.reply_text("У вас пока нет сохранённых дней рождения.")
        return

    today = date.today()
    entries = []
    for person in people:
        birth_date = datetime.strptime(person["date"], "%Y-%m-%d").date()
        next_bd, age, days_left = next_birthday_info(birth_date, today)
        entries.append((days_left, next_bd, age, person["name"], birth_date))

    # сортируем по количеству дней до ближайшего дня рождения
    entries.sort(key=lambda x: x[0])

    lines = ["Ближайшие дни рождения:"]
    for days_left, next_bd, age, name, birth_date in entries:
        original_str = birth_date.strftime("%d.%m.%Y")
        if days_left == 0:
            postfix = "— день рождения сегодня!"
        else:
            postfix = f"— через {days_left} дн."
        lines.append(
            f"{original_str} — {name}, ему(ей) исполнится {age} лет {postfix}"
        )

    await update.message.reply_text("\n".join(lines))


async def send_reminders(context: ContextTypes.DEFAULT_TYPE) -> None:
    today = date.today()
    data = load_data()

    for chat_id, people in data.items():
        for person in people:
            birth_date = datetime.strptime(person["date"], "%Y-%m-%d").date()
            _, age, days_left = next_birthday_info(birth_date, today)

            if days_left not in (10, 5, 1, 0):
                continue

            original_str = birth_date.strftime("%d.%m.%Y")

            if days_left == 0:
                text = (
                    f"Сегодня день рождения {person['name']} "
                    f"({original_str})! Ему(ей) исполняется {age} лет. "
                    "Не забудьте поздравить! 🎉"
                )
            else:
                text = (
                    f"Через {days_left} дн. день рождения {person['name']} "
                    f"({original_str}). Ему(ей) исполнится {age} лет."
                )

            await context.bot.send_message(chat_id=int(chat_id), text=text)


def main() -> None:
    # ВНИМАНИЕ: хранить токен прямо в коде небезопасно.
    # Не выкладывайте этот файл в публичный доступ (GitHub и т.п.).
    token = "8693973787:AAFh_Q2G16PfET1iicLfGPr5MivomxrKx_8"

    application = ApplicationBuilder().token(token).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("add_date", add_date))
    application.add_handler(CommandHandler("list", list_birthdays))

    # ежедневные напоминания в 9:00 по времени сервера
    application.job_queue.run_daily(
        send_reminders,
        time=dtime(hour=9, minute=0),
        name="birthday_reminders",
    )

    application.run_polling()


if __name__ == "__main__":
    main()

