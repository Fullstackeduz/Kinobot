import sqlite3
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler, MessageHandler,
    ContextTypes, ConversationHandler, filters
)

# ====== SOZLAMALAR ======
BOT_TOKEN = "7883718624:AAGEf9iP8EZ9ONIkna638K01u0UT_ji3i6Q"
ADMIN_IDS = [5997189940]                 # admin ID
CHANNEL_USERNAME = "@ilovalarolami7"    # kanal
DB_PATH = "kino_panel.db"

# ====== LOGGING ======
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ====== STATE ======
ASK_CODE, ASK_TITLE, ASK_DESC, ASK_LINK, CONFIRM = range(5)

# ====== DB ======
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS movies (
        code INTEGER PRIMARY KEY,
        title TEXT,
        description TEXT,
        link TEXT
    )
    """)
    conn.commit()
    conn.close()

def add_movie(code: int, title: str, description: str, link: str):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO movies (code, title, description, link) VALUES (?,?,?,?)",
                (code, title, description, link))
    conn.commit()
    conn.close()

def get_movie(code: int):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("SELECT code, title, description, link FROM movies WHERE code=?", (code,))
    row = cur.fetchone()
    conn.close()
    return row

# ====== OBUNA TEKSHIRISH ======
async def is_subscribed(app, user_id: int) -> bool:
    try:
        member = await app.bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status in ("creator", "administrator", "member")
    except:
        return False

# ====== ADMIN PANEL ======
async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id not in ADMIN_IDS:
        return await update.message.reply_text("❌ Siz admin emassiz.")
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎬 Kino qo‘shish", callback_data="add_kino")],
    ])
    await update.message.reply_text("🔧 Admin panel", reply_markup=kb)

async def panel_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "add_kino":
        await query.message.reply_text("Kodni kiriting (faqat raqam, masalan: 1)")
        return ASK_CODE
    return ConversationHandler.END

# ====== QADAM-BY-QADAM KINO QO‘SHISH ======
async def ask_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit():
        await update.message.reply_text("❌ Kod faqat raqam bo‘lishi kerak. Qayta kiriting:")
        return ASK_CODE
    context.user_data["code"] = int(text)
    await update.message.reply_text("Nomini kiriting:")
    return ASK_TITLE

async def ask_title(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["title"] = update.message.text.strip()
    await update.message.reply_text("Izohni kiriting:")
    return ASK_DESC

async def ask_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["desc"] = update.message.text.strip()
    await update.message.reply_text("Ssilkani kiriting:")
    return ASK_LINK

async def ask_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["link"] = update.message.text.strip()
    data = context.user_data
    text = (
        f"✅ Tasdiqlaysizmi?\n\n"
        f"📌 Kod: {data['code']}\n"
        f"🎬 Nomi: {data['title']}\n"
        f"💬 Izoh: {data['desc']}\n"
        f"🔗 Link: {data['link']}"
    )
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Saqlash", callback_data="save_movie")],
        [InlineKeyboardButton("❌ Bekor qilish", callback_data="cancel_movie")]
    ])
    await update.message.reply_text(text, reply_markup=kb)
    return CONFIRM

async def confirm_movie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "save_movie":
        data = context.user_data
        add_movie(int(data["code"]), data["title"], data["desc"], data["link"])
        await query.edit_message_text("🎬 Film saqlandi ✅")
    else:
        await query.edit_message_text("❌ Bekor qilindi.")
    return ConversationHandler.END

# ====== FOYDALANUVCHI KOD KIRITSA ======
async def handle_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    if not text.isdigit():
        return
    code = int(text)
    subscribed = await is_subscribed(context.application, update.effective_user.id)
    if not subscribed:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 Kanalga obuna bo‘lish", url=f"https://t.me/{CHANNEL_USERNAME.lstrip('@')}")],
            [InlineKeyboardButton("✅ Obunani tekshirish", callback_data="check_sub")]
        ])
        await update.message.reply_text("❌ Avval kanalga obuna bo‘ling.", reply_markup=kb)
        return
    movie = get_movie(code)
    if not movie:
        await update.message.reply_text("❌ Bunday kodli kino yo‘q.")
        return
    code, title, desc, link = movie
    await update.message.reply_text(
        f"🎬 <b>{title}</b>\n💬 {desc}\n🔗 {link}",
        parse_mode="HTML"
    )

async def check_sub_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    subscribed = await is_subscribed(context.application, query.from_user.id)
    if subscribed:
        await query.edit_message_text("✅ Obuna tasdiqlandi. Endi kod kiriting.")
    else:
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 Kanalga obuna bo‘lish", url=f"https://t.me/{CHANNEL_USERNAME.lstrip('@')}")],
            [InlineKeyboardButton("✅ Obunani tekshirish", callback_data="check_sub")]
        ])
        await query.edit_message_text("❌ Obuna qilinmagan.", reply_markup=kb)

# ====== MAIN ======
def main():
    init_db()
    app = Application.builder().token(BOT_TOKEN).build()

    # Admin panel
    conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(panel_callback, pattern="add_kino")],
        states={
            ASK_CODE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_code)],
            ASK_TITLE: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_title)],
            ASK_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_desc)],
            ASK_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_link)],
            CONFIRM: [CallbackQueryHandler(confirm_movie, pattern="(save_movie|cancel_movie)")]
        },
        fallbacks=[]
    )

    app.add_handler(CommandHandler("panel", panel))
    app.add_handler(conv)

    # Oddiy foydalanuvchi kod kiritishi
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_code))
    app.add_handler(CallbackQueryHandler(check_sub_callback, pattern="check_sub"))

    print("Bot ishga tushdi...")
    app.run_polling()

if __name__ == "__main__":
    main()