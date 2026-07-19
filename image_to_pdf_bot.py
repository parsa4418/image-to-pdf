from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import img2pdf
import tempfile

TOKEN = "8066482420:AAFD39VgPtnRbYHHPw0wPYxdhVfDHwtkZds"

# ================== سرور برای Render ==================
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'OK')

def start_web_server():
    port = int(os.environ.get('PORT', 10000))
    server = HTTPServer(('0.0.0.0', port), HealthCheckHandler)
    server.serve_forever()

# ================== دیکشنری‌ها ==================
user_images = {}      # {chat_id: [list_of_image_paths]}
user_status_msg = {}  # {chat_id: message_id}

# ================== محدودیت‌ها ==================
MAX_IMAGES = 50
MAX_TOTAL_SIZE = 50 * 1024 * 1024
MAX_IMAGE_SIZE = 5 * 1024 * 1024

# ================== منوی اصلی ==================
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("📸 ارسال عکس", callback_data="send_photos")],
        [InlineKeyboardButton("📄 تبدیل به PDF", callback_data="convert")],
        [InlineKeyboardButton("❌ لغو", callback_data="cancel")],
        [InlineKeyboardButton("ℹ️ راهنما", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ================== منوی بدون دکمه‌ی لغو ==================
def get_keyboard_without_cancel():
    keyboard = [
        [InlineKeyboardButton("📸 ارسال عکس", callback_data="send_photos")],
        [InlineKeyboardButton("📄 تبدیل به PDF", callback_data="convert")],
        [InlineKeyboardButton("ℹ️ راهنما", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ================== دستور /start ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    user_images[chat_id] = []
    
    msg = await update.message.reply_text(
        "📄 **ربات تبدیل عکس به PDF**\n\n"
        "🔹 دکمه‌ی «ارسال عکس» رو بزن.\n"
        "🔹 عکس‌ها رو یکی‌یکی بفرست.\n"
        "🔹 بعد از ارسال همه، دکمه‌ی «تبدیل به PDF» رو بزن.\n\n"
        f"⚠️ محدودیت‌ها:\n"
        f"• حداکثر {MAX_IMAGES} عکس\n"
        f"• حداکثر ۵ مگابایت برای هر عکس\n"
        f"• حداکثر ۵۰ مگابایت برای کل عکس‌ها",
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown"
    )
    user_status_msg[chat_id] = msg.message_id

# ================== آپدیت پیام وضعیت ==================
async def update_status_message(chat_id, context, count, total_size):
    try:
        text = (
            f"📸 **حالت دریافت عکس فعال است!**\n\n"
            f"✅ تعداد عکس‌های دریافت شده: **{count}**\n"
            f"💾 حجم کل: **{total_size}** مگابایت\n\n"
            f"📄 بعد از اتمام ارسال، دکمه‌ی «تبدیل به PDF» رو بزن."
        )
        
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=user_status_msg[chat_id],
            text=text,
            reply_markup=get_main_keyboard(),
            parse_mode="Markdown"
        )
    except Exception as e:
        print(f"Error updating status: {e}")

# ================== هندلر دکمه‌ها ==================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    chat_id = query.message.chat_id

    # ===== دکمه‌ی ارسال عکس =====
    if data == "send_photos":
        user_images[chat_id] = []
        user_status_msg[chat_id] = query.message.message_id
        
        await query.edit_message_text(
            "📸 **حالت دریافت عکس فعال شد!**\n\n"
            "🔹 حالا عکس‌ها رو یکی‌یکی بفرست.\n"
            "🔹 بعد از ارسال همه، دکمه‌ی «تبدیل به PDF» رو بزن.\n"
            f"📊 تعداد فعلی: ۰ عکس",
            reply_markup=get_main_keyboard(),
            parse_mode="Markdown"
        )
        return

    # ===== دکمه‌ی لغو =====
    if data == "cancel":
        if chat_id in user_images and user_images[chat_id]:
            for path in user_images[chat_id]:
                try:
                    os.remove(path)
                except:
                    pass
            user_images[chat_id] = []
        
        await query.edit_message_text(
            "❌ عملیات لغو شد.\n\n"
            "📄 برای شروع دوباره، دکمه‌ی «ارسال عکس» رو بزن.",
            reply_markup=get_main_keyboard()
        )
        return

    # ===== دکمه‌ی راهنما =====
    if data == "help":
        await query.edit_message_text(
            "📖 **راهنما:**\n\n"
            "1️⃣ دکمه‌ی «ارسال عکس» رو بزن.\n"
            "2️⃣ عکس‌ها رو یکی‌یکی بفرست.\n"
            "3️⃣ بعد از ارسال همه، دکمه‌ی «تبدیل به PDF» رو بزن.\n"
            "4️⃣ فایل PDF رو دریافت کن.\n\n"
            f"⚠️ محدودیت‌ها:\n"
            f"• حداکثر {MAX_IMAGES} عکس\n"
            f"• حداکثر ۵ مگابایت برای هر عکس\n"
            f"• حداکثر ۵۰ مگابایت برای کل عکس‌ها",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 برگشت", callback_data="back")]
            ])
        )
        return

    # ===== دکمه‌ی برگشت =====
    if data == "back":
        await query.edit_message_text(
            "📄 **ربات تبدیل عکس به PDF**\n\n"
            "🔹 دکمه‌ی «ارسال عکس» رو بزن تا عکس‌ها رو بفرستی.\n"
            "🔹 بعدش دکمه‌ی «تبدیل به PDF» رو بزن.",
            reply_markup=get_main_keyboard()
        )
        return

    # ===== دکمه‌ی تبدیل به PDF =====
    if data == "convert":
        if chat_id not in user_images or not user_images[chat_id]:
            await query.edit_message_text(
                "❌ هیچ عکسی دریافت نشده!\n\n"
                "📸 اول دکمه‌ی «ارسال عکس» رو بزن و عکس‌ها رو بفرست.",
                reply_markup=get_main_keyboard()
            )
            return

        count = len(user_images[chat_id])
        await query.edit_message_text(
            f"🔄 در حال تبدیل **{count}** عکس به PDF...\n"
            "⏳ لطفاً صبر کن (ممکنه ۱-۲ دقیقه طول بکشه)."
        )

        try:
            image_paths = user_images[chat_id]
            
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_pdf:
                pdf_path = tmp_pdf.name
                with open(pdf_path, "wb") as f:
                    f.write(img2pdf.convert(
                        image_paths,
                        layout_fun=img2pdf.get_layout_fun(
                            (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
                        )
                    ))
            
            pdf_size = os.path.getsize(pdf_path) / (1024 * 1024)
            
            with open(pdf_path, "rb") as f:
                await query.message.reply_document(
                    f,
                    caption=f"✅ **PDF ساخته شد!**\n"
                            f"📊 تعداد عکس‌ها: {count}\n"
                            f"📦 حجم PDF: {pdf_size:.2f} مگابایت",
                    filename="output.pdf"
                )
            
            for path in image_paths:
                try:
                    os.remove(path)
                except:
                    pass
            os.remove(pdf_path)
            user_images[chat_id] = []
            
            await query.edit_message_text(
                "✅ تبدیل با موفقیت انجام شد!\n\n"
                "📸 برای تبدیل دوباره، دکمه‌ی «ارسال عکس» رو بزن.",
                reply_markup=get_main_keyboard()
            )
            
        except Exception as e:
            await query.edit_message_text(
                f"❌ خطا در ساخت PDF:\n{e}",
                reply_markup=get_main_keyboard()
            )

# ================== هندلر عکس‌ها ==================
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    
    if chat_id not in user_images:
        user_images[chat_id] = []
    
    if len(user_images[chat_id]) >= MAX_IMAGES:
        await update.message.reply_text(f"❌ حداکثر {MAX_IMAGES} عکس مجاز است!")
        return
    
    photo = update.message.photo[-1]
    
    if photo.file_size > MAX_IMAGE_SIZE:
        await update.message.reply_text("❌ حجم هر عکس نباید بیشتر از ۵ مگابایت باشه!")
        return
    
    total_size = 0
    for path in user_images[chat_id]:
        try:
            total_size += os.path.getsize(path)
        except:
            pass
    
    if total_size + photo.file_size > MAX_TOTAL_SIZE:
        await update.message.reply_text("❌ حجم کل عکس‌ها از ۵۰ مگابایت بیشتر شد!")
        return
    
    try:
        file = await context.bot.get_file(photo.file_id)
        
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            image_path = tmp.name
            await file.download_to_drive(image_path)
        
        user_images[chat_id].append(image_path)
        count = len(user_images[chat_id])
        
        await update_status_message(
            chat_id=chat_id,
            context=context,
            count=count,
            total_size=total_size // (1024 * 1024)
        )
        
    except Exception as e:
        await update.message.reply_text(f"❌ خطا در دریافت عکس:\n{e}")

# ================== اجرا ==================
def main():
    threading.Thread(target=start_web_server, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))

    print("✅ ربات تبدیل عکس به PDF (نسخه‌ی نهایی) روشن شد!")
    print(f"📊 محدودیت‌ها: {MAX_IMAGES} عکس، {MAX_TOTAL_SIZE // (1024*1024)} مگابایت")
    app.run_polling()

if __name__ == "__main__":
    main()
