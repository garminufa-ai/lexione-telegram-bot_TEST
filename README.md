# LexiOne Bot

Telegram-бот для хранения и поиска документов.

## Функции

- 📄 **Приём документов** — PDF, DOCX, TXT
- 🔍 **Поиск по названию** — напишите что ищете
- 📁 **Список документов** — команда `/docs`
- 📥 **Скачивание** — кнопки под списком

## Установка

```bash
# Клонировать репозиторий
git clone https://github.com/your-repo/lexione-telegram-bot.git
cd lexione-telegram-bot

# Создать виртуальное окружение
python -m venv .venv
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Linux/Mac

# Установить зависимости
pip install -r requirements.txt

# Создать .env файл
cp .env.example .env
# Заполнить TELEGRAM_BOT_TOKEN
```

## Запуск

```bash
python app.py
```

## Использование

1. `/start` — начало работы
2. Отправьте PDF/DOCX/TXT файл — бот сохранит
3. Напишите название — бот найдёт и пришлёт
4. `/docs` — список всех документов

## Структура

```
lexione-telegram-bot/
├── app.py           # Основной код бота
├── config.py        # Конфигурация
├── requirements.txt # Зависимости
├── .env             # Токены (не в git!)
├── .gitignore
├── uploads/         # Загруженные файлы
└── lexione.db       # База данных SQLite
```

## Технологии

- Python 3.10+
- aiogram 3.x
- SQLAlchemy + SQLite
- python-dotenv

