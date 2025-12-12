"""
LexiOne Bot — ПРОДАКШЕН ВЕРСИЯ
"""
import asyncio
import uuid
import os
import logging
from pathlib import Path
from datetime import datetime

from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, Router, F
from aiogram.types import Message, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery, ContentType
from aiogram.filters import CommandStart, Command
from aiogram.enums import ParseMode

from sqlalchemy import Column, Integer, String, DateTime, JSON, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Логирование
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s")
log = logging.getLogger(__name__)

# ============ КОНФИГ ============
load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN не найден!")

BASE_DIR = Path(__file__).parent
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(exist_ok=True)
DB_PATH = BASE_DIR / "lexione.db"

log.info(f"Токен: {TOKEN[:15]}...")
log.info(f"Uploads: {UPLOADS_DIR}")

# ============ БАЗА ДАННЫХ ============
Base = declarative_base()

class Document(Base):
    __tablename__ = "documents"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, index=True)
    file_path = Column(String(500))
    file_name = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)

engine = create_engine(f"sqlite:///{DB_PATH}")
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)
log.info("БД готова")

def db_save(user_id, file_path, file_name):
    with Session() as s:
        doc = Document(user_id=user_id, file_path=file_path, file_name=file_name)
        s.add(doc)
        s.commit()
        s.refresh(doc)
        return doc.id

def db_get(doc_id, user_id):
    with Session() as s:
        doc = s.query(Document).filter(Document.id == doc_id, Document.user_id == user_id).first()
        return {"id": doc.id, "file_path": doc.file_path, "file_name": doc.file_name} if doc else None

def db_list(user_id, limit=15):
    with Session() as s:
        docs = s.query(Document).filter(Document.user_id == user_id).order_by(Document.created_at.desc()).limit(limit).all()
        return [{"id": d.id, "file_name": d.file_name, "file_path": d.file_path} for d in docs]

def db_search(user_id, query, limit=10):
    with Session() as s:
        docs = s.query(Document).filter(
            Document.user_id == user_id,
            Document.file_name.ilike(f"%{query}%")
        ).limit(limit).all()
        return [{"id": d.id, "file_name": d.file_name, "file_path": d.file_path} for d in docs]

# ============ БОТ ============
bot = Bot(token=TOKEN)
dp = Dispatcher()

# Роутер для команд
cmd_router = Router(name="commands")

# Роутер для документов  
doc_router = Router(name="documents")

# Роутер для текста (ПОСЛЕДНИЙ!)
text_router = Router(name="text")

SUPPORTED = (".pdf", ".docx", ".doc", ".txt")

# ============ КОМАНДЫ ============
@cmd_router.message(CommandStart())
async def cmd_start(message: Message):
    log.info(f"START от {message.from_user.id}")
    await message.answer(
        f"👋 Привет, {message.from_user.first_name}!\n\n"
        "Я **LexiOne** — храню и нахожу документы.\n\n"
        "📄 **Отправь файл** — сохраню\n"
        "🔍 **Напиши запрос** — найду\n\n"
        "/docs — список документов",
        parse_mode=ParseMode.MARKDOWN
    )

@cmd_router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📄 Отправь PDF/DOCX/TXT — сохраню\n"
        "🔍 Напиши что искать — найду\n"
        "/docs — все документы"
    )

@cmd_router.message(Command("docs"))
async def cmd_docs(message: Message):
    log.info(f"DOCS от {message.from_user.id}")
    docs = db_list(message.from_user.id)
    
    if not docs:
        await message.answer("📭 Нет документов. Отправь файл!")
        return
    
    text = "📁 **Документы:**\n\n"
    btns = []
    for d in docs[:10]:
        name = d["file_name"][:28] if d["file_name"] else "файл"
        text += f"📄 {name}\n"
        btns.append([InlineKeyboardButton(text=f"📥 {name[:20]}", callback_data=f"get:{d['id']}")])
    
    await message.answer(text, parse_mode=ParseMode.MARKDOWN,
                        reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

# ============ ДОКУМЕНТЫ ============
@doc_router.message(F.content_type == ContentType.DOCUMENT)
async def handle_document(message: Message):
    """Приём документов"""
    log.info(f"DOCUMENT от {message.from_user.id}: {message.document.file_name}")
    
    doc = message.document
    filename = doc.file_name or "document"
    user_id = message.from_user.id
    ext = Path(filename).suffix.lower()
    
    if ext not in SUPPORTED:
        await message.answer(f"❌ Формат {ext} не поддерживается.\nПоддерживаются: PDF, DOCX, TXT")
        return
    
    try:
        # Скачиваем
        file = await bot.get_file(doc.file_id)
        file_io = await bot.download_file(file.file_path)
        file_data = file_io.read()
        log.info(f"Скачано {len(file_data)} байт")
        
        # Сохраняем файл
        saved_name = f"{uuid.uuid4().hex[:10]}{ext}"
        user_dir = UPLOADS_DIR / str(user_id)
        user_dir.mkdir(exist_ok=True)
        file_path = user_dir / saved_name
        file_path.write_bytes(file_data)
        log.info(f"Файл сохранён: {file_path}")
        
        # В БД
        doc_id = db_save(user_id, str(file_path), filename)
        log.info(f"В БД: ID={doc_id}")
        
        await message.answer(
            f"✅ **Сохранено!**\n\n"
            f"📄 {filename}\n"
            f"🆔 ID: {doc_id}",
            parse_mode=ParseMode.MARKDOWN
        )
        
    except Exception as e:
        log.error(f"ОШИБКА: {e}")
        await message.answer(f"❌ Ошибка: {e}")

@doc_router.message(F.content_type == ContentType.PHOTO)
async def handle_photo(message: Message):
    log.info(f"PHOTO от {message.from_user.id}")
    await message.answer("📷 Отправь документ как файл:\n📎 → Файл")

# ============ CALLBACK ============
@doc_router.callback_query(F.data.startswith("get:"))
async def callback_get(callback: CallbackQuery):
    doc_id = int(callback.data.split(":")[1])
    log.info(f"GET:{doc_id} от {callback.from_user.id}")
    
    doc = db_get(doc_id, callback.from_user.id)
    if not doc:
        await callback.answer("❌ Не найден", show_alert=True)
        return
    
    fp = Path(doc["file_path"])
    if not fp.exists():
        await callback.answer("❌ Файл удалён", show_alert=True)
        return
    
    await callback.message.answer_document(FSInputFile(fp, filename=doc["file_name"]))
    await callback.answer("✅")

# ============ ТЕКСТ (поиск) ============
@text_router.message(F.text)
async def handle_text(message: Message):
    """Поиск документов"""
    if message.text.startswith("/"):
        return
    
    query = message.text.strip()
    user_id = message.from_user.id
    log.info(f"SEARCH от {user_id}: {query}")
    
    docs = db_search(user_id, query)
    if not docs:
        docs = db_list(user_id, limit=5)
    
    if not docs:
        await message.answer("📭 Документов нет. Отправь файл!")
        return
    
    if len(docs) == 1:
        d = docs[0]
        fp = Path(d["file_path"])
        if fp.exists():
            await message.answer_document(FSInputFile(fp, filename=d["file_name"]))
            return
    
    text = f"📁 Найдено: {len(docs)}\n\n"
    btns = []
    for d in docs[:8]:
        name = d["file_name"][:25] if d["file_name"] else "файл"
        text += f"📄 {name}\n"
        btns.append([InlineKeyboardButton(text=f"📥 {name[:20]}", callback_data=f"get:{d['id']}")])
    
    await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=btns))

# ============ ЗАПУСК ============
async def main():
    # Подключаем роутеры В ПРАВИЛЬНОМ ПОРЯДКЕ!
    dp.include_router(cmd_router)   # Команды первые
    dp.include_router(doc_router)   # Документы вторые
    dp.include_router(text_router)  # Текст ПОСЛЕДНИЙ!
    
    log.info("🚀 LexiOne запущен!")
    
    # ВАЖНО: указываем какие updates принимать!
    await dp.start_polling(
        bot,
        allowed_updates=["message", "callback_query"]
    )

if __name__ == "__main__":
    asyncio.run(main())
