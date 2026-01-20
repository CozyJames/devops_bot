import os
import re
import logging
import psycopg2
import html
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

load_dotenv()

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("TOKEN")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

WAIT_EMAIL_TEXT, WAIT_EMAIL_SAVE, WAIT_PHONE_TEXT, WAIT_PHONE_SAVE = range(4)

def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        dbname=DB_NAME
    )

def get_db_data(query):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        return rows
    except Exception as e:
        logger.error(f"DB Error: {e}")
        return None

def save_to_db(query, data):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.executemany(query, data)
        conn.commit()
        conn.close()
        return True
    except Exception as e:
        logger.error(f"DB Error: {e}")
        return False

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Команды:\n"
        "/get_emails\n"
        "/get_phone_numbers\n"
        "/get_repl_logs\n"
        "/find_email\n"
        "/find_phone_number"
    )
    await update.message.reply_text(text)

async def get_emails(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = get_db_data("SELECT email FROM emails ORDER BY id DESC LIMIT 15;")
    if rows:
        msg = "\n".join([r[0] for r in rows])
        await update.message.reply_text(f"Список Email:\n{msg}")
    else:
        await update.message.reply_text("Пусто или ошибка.")

async def get_phones(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rows = get_db_data("SELECT phone FROM phones ORDER BY id DESC LIMIT 15;")
    if rows:
        msg = "\n".join([r[0] for r in rows])
        await update.message.reply_text(f"Список телефонов:\n{msg}")
    else:
        await update.message.reply_text("Пусто или ошибка.")

async def get_repl_logs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        log_dir = "/var/log/postgresql_master"
        if not os.path.exists(log_dir):
            await update.message.reply_text("Папка логов не найдена.")
            return

        files = [os.path.join(log_dir, f) for f in os.listdir(log_dir) if f.startswith('postgresql')]
        if not files:
            await update.message.reply_text("Файлов логов нет.")
            return

        latest_log = max(files, key=os.path.getmtime)
        
        found_lines = []
        with open(latest_log, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                if any(x in line for x in ['replication', 'standby', 'walsender']):
                    found_lines.append(line.strip())
        
        result = "\n".join(found_lines[-10:])
        msg = html.escape(result if result else "Нет записей о репликации.")
        await update.message.reply_text(f"Логи репликации:\n<pre>{msg}</pre>", parse_mode='HTML')
        
    except Exception as e:
        await update.message.reply_text(f"Ошибка: {e}")

async def find_email_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отправьте текст для поиска Email.")
    return WAIT_EMAIL_TEXT

async def find_email_process(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    emails = list(set(re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', text)))
    
    if not emails:
        await update.message.reply_text("Ничего не найдено.")
        return ConversationHandler.END
    
    context.user_data['emails'] = emails
    kb = [["Да", "Нет"]]
    await update.message.reply_text(
        f"Найдено: {len(emails)}\n" + "\n".join(emails) + "\n\nСохранить?",
        reply_markup=ReplyKeyboardMarkup(kb, one_time_keyboard=True, resize_keyboard=True)
    )
    return WAIT_EMAIL_SAVE

async def save_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "Да":
        data = [(e,) for e in context.user_data['emails']]
        if save_to_db("INSERT INTO emails (email) VALUES (%s)", data):
            await update.message.reply_text("Сохранено.", reply_markup=ReplyKeyboardRemove())
        else:
            await update.message.reply_text("Ошибка БД.", reply_markup=ReplyKeyboardRemove())
    else:
        await update.message.reply_text("Отмена.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

async def find_phone_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отправьте текст для поиска телефонов.")
    return WAIT_PHONE_TEXT

async def find_phone_process(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    phones = list(set(re.findall(r'(?:\+7|8)[\s\-(]?\d{3}[)\s\-]?\s?\d{3}[\s\-]?\d{2}[\s\-]?\d{2}', text)))
    
    if not phones:
        await update.message.reply_text("Ничего не найдено.")
        return ConversationHandler.END
    
    context.user_data['phones'] = phones
    kb = [["Да", "Нет"]]
    await update.message.reply_text(
        f"Найдено: {len(phones)}\n" + "\n".join(phones) + "\n\nСохранить?",
        reply_markup=ReplyKeyboardMarkup(kb, one_time_keyboard=True, resize_keyboard=True)
    )
    return WAIT_PHONE_SAVE

async def save_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.text == "Да":
        data = [(p,) for p in context.user_data['phones']]
        if save_to_db("INSERT INTO phones (phone) VALUES (%s)", data):
            await update.message.reply_text("Сохранено.", reply_markup=ReplyKeyboardRemove())
        else:
            await update.message.reply_text("Ошибка БД.", reply_markup=ReplyKeyboardRemove())
    else:
        await update.message.reply_text("Отмена.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Отменено.", reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END

def main():
    if not TOKEN:
        print("Error: TOKEN not found")
        return

    app = Application.builder().token(TOKEN).build()

    email_handler = ConversationHandler(
        entry_points=[CommandHandler("find_email", find_email_start)],
        states={
            WAIT_EMAIL_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, find_email_process)],
            WAIT_EMAIL_SAVE: [MessageHandler(filters.Regex("^(Да|Нет)$"), save_email)]
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )

    phone_handler = ConversationHandler(
        entry_points=[CommandHandler("find_phone_number", find_phone_start)],
        states={
            WAIT_PHONE_TEXT: [MessageHandler(filters.TEXT & ~filters.COMMAND, find_phone_process)],
            WAIT_PHONE_SAVE: [MessageHandler(filters.Regex("^(Да|Нет)$"), save_phone)]
        },
        fallbacks=[CommandHandler("cancel", cancel)]
    )

    app.add_handler(email_handler)
    app.add_handler(phone_handler)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("get_emails", get_emails))
    app.add_handler(CommandHandler("get_phone_numbers", get_phones))
    app.add_handler(CommandHandler("get_repl_logs", get_repl_logs))

    print("Bot started")
    app.run_polling()

if __name__ == "__main__":
    main()