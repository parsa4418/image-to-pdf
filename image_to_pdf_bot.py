from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
import img2pdf
import tempfile
import time

TOKEN = "8066482420:AAFD39VgPtnRbYHHPw0wPYxdhVfDHwtkZds"  # ← توکن خودت رو بذار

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

# ================== دیکشنری ذخیره‌ی عکس‌ها ==================
user_images = {}  # {chat_id: [list_of_image_paths]}

# ================== محدودیت‌ها ==================
MAX_IMAGES = 50          # حداکثر تعداد عکس
MAX_TOTAL_SIZE = 50 * 1024 * 1024  # ۵۰ مگابایت
MAX_IMAGE_SIZE = 5 * 1024 * 1024   # ۵ مگابایت برای هر عکس

# ================== منوی اصلی ==================
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("📸 شروع تبدیل", callback_data="convert")],
        [InlineKeyboardButton("🗑️ پاک کردن عکس‌ها", callback_data="clear")],
        [InlineKeyboardButton("ℹ️ راهنما", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

# ================== دستور /start ==================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📄 **ربات تبدیل عکس به PDF**\n\n"
        "🔹 هر تعداد عکس (حداکثر ۵۰ عدد) بفرست.\n"
        "🔹 بعد از فرستادن همه، دکمه‌ی «شروع تبدیل» رو بزن.\n"
        "🔹 حجم هر عکس: حداکثر ۵ مگابایت\n"
        "🔹 حجم کل عکس‌ها: حداکثر ۵۰ مگابایت\n"
        "🔹 فرمت‌های پشتیبانی: JPG, PNG, JPEG, WEBP",
        reply_markup=get_main_keyboard(),
        parse_mode="Markdown"
    )

# ================== هندلر عکس‌ها ==================
async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    
    # ایجاد لیست برای کاربر
    if chat_id not in user_images:
        user_images[chat_id] = []
    
    # چک کردن تعداد عکس‌ها
    if len(user_images[chat_id]) >= MAX_IMAGES:
        await update.message.reply_text(f"❌ حداکثر {MAX_IMAGES} عکس مجاز است!")
        return
    
    photo = update.message.photo[-1]  # بهترین کیفیت
    
    # چک کردن حجم هر عکس
    if photo.file_size > MAX_IMAGE_SIZE:
        await update.message.reply_text("❌ حجم هر عکس نباید بیشتر از ۵ مگابایت باشه!")
        return
    
    # محاسبه حجم کل عکس‌ها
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
        # دانلود عکس
        file = await context.bot.get_file(photo.file_id)
        
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            image_path = tmp.name
            await file.download_to_drive(image_path)
        
        user_images[chat_id].append(image_path)
        count = len(user_images[chat_id])
        
        await update.message.reply_text(
            f"✅ عکس شماره **{count}** دریافت شد.\n"
            f"📊 تعداد کل: {count} عکس\n"
            f"💾 حجم کل: {total_size // (1024*1024)} مگابایت\n\n"
            "برای تبدیل، دکمه‌ی «شروع تبدیل» رو بزن.",
            parse_mode="Markdown"
        )
        
    except Exception as e:
        await update.message.reply_text(f"❌ خطا در دریافت عکس:\n{e}")

# ================== هندلر دکمه‌ها ==================
async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    chat_id = query.message.chat_id

    if data == "help":
        await query.edit_message_text(
            "📖 **راهنما:**\n\n"
            "1️⃣ عکس‌ها رو یکی‌یکی بفرست.\n"
            "2️⃣ بعد از ارسال همه، دکمه‌ی «شروع تبدیل» رو بزن.\n"
            "3️⃣ فایل PDF رو دریافت کن.\n\n"
            f"⚠️ محدودیت‌ها:\n"
            f"• حداکثر {MAX_IMAGES} عکس\n"
            f"• حداکثر ۵ مگابایت برای هر عکس\n"
            f"• حداکثر ۵۰ مگابایت برای کل عکس‌ها",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("🔙 برگشت", callback_data="back")]
            ])
        )
        return

    if data == "back":
        await query.edit_message_text(
            "📄 **ربات تبدیل عکس به PDF**\n\n"
            "🔹 عکس‌های خودت رو بفرست.\n"
            "🔹 بعد از فرستادن همه، دکمه‌ی «شروع تبدیل» رو بزن.",
            reply_markup=get_main_keyboard()
        )
        return

    if data == "clear":
        if chat_id in user_images and user_images[chat_id]:
            for path in user_images[chat_id]:
                try:
                    os.remove(path)
                except:
                    pass
            user_images[chat_id] = []
            await query.edit_message_text("🗑️ همه‌ی عکس‌ها پاک شدند.")
        else:
            await query.edit_message_text("ℹ️ هیچ عکسی برای پاک کردن وجود ندارد.")
        return

    if data == "convert":
        if chat_id not in user_images or not user_images[chat_id]:
            await query.edit_message_text("❌ هیچ عکسی دریافت نشده! اول عکس بفرست.")
            return

        count = len(user_images[chat_id])
        await query.edit_message_text(
            f"🔄 در حال تبدیل **{count}** عکس به PDF...\n"
            "⏳ لطفاً صبر کن (ممکنه ۱-۲ دقیقه طول بکشه)."
        )

        try:
            image_paths = user_images[chat_id]
            
            # تبدیل با img2pdf (بهینه‌ترین روش)
            with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp_pdf:
                pdf_path = tmp_pdf.name
                
                # تبدیل با تنظیمات بهینه
                with open(pdf_path, "wb") as f:
                    f.write(img2pdf.convert(
                        image_paths,
                        layout_fun=img2pdf.get_layout_fun(
                            (img2pdf.mm_to_pt(210), img2pdf.mm_to_pt(297))
                        )
                    ))
            
            # محاسبه حجم PDF
            pdf_size = os.path.getsize(pdf_path) / (1024 * 1024)
            
            # ارسال PDF
            with open(pdf_path, "rb") as f:
                await query.message.reply_document(
                    f,
                    caption=f"✅ **PDF ساخته شد!**\n"
                            f"📊 تعداد عکس‌ها: {count}\n"
                            f"📦 حجم PDF: {pdf_size:.2f} مگابایت",
                    filename="output.pdf"
                )
            
            # پاک کردن فایل‌ها
            for path in image_paths:
                try:
                    os.remove(path)
                except:
                    pass
            os.remove(pdf_path)
            user_images[chat_id] = []
            
            await query.edit_message_text("✅ تبدیل با موفقیت انجام شد!")
            
        except img2pdf.ImageOpenError as e:
            await query.edit_message_text(f"❌ خطا در باز کردن یکی از عکس‌ها:\n{e}")
        except img2pdf.ImageSizeError as e:
            await query.edit_message_text(f"❌ خطا در اندازه‌ی عکس‌ها:\n{e}")
        except Exception as e:
            await query.edit_message_text(f"❌ خطا در ساخت PDF:\n{e}")

# ================== اجرا ==================
def main():
    # اجرای سرور در ترد جداگانه
    threading.Thread(target=start_web_server, daemon=True).start()

    app = Application.builder().token(TOKEN).build()
    
    # اضافه کردن هندلرها
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(button_handler))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    
    print("✅ ربات تبدیل عکس به PDF (نسخه‌ی نهایی) روشن شد!")
    print(f"📊 محدودیت‌ها: {MAX_IMAGES} عکس، {MAX_TOTAL_SIZE // (1024*1024)} مگابایت")
    app.run_polling()

if __name__ == "__main__":
    main()
