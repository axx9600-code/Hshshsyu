#!/usr/bin/env python3
"""
بوت تصميم فيديوات اطفال - Motion Control
الترتيب: صورة → فيديو/رابط → دفع بالنجوم → انتظار 20 دقيقة → المالك يسوي الفيديو → يرسله للمستخدم
"""

import os
import logging
import sqlite3
import json
from datetime import datetime
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    LabeledPrice,
    BotCommand,
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    PreCheckoutQueryHandler,
    filters,
    ContextTypes,
)

# ============== الإعدادات ==============
BOT_TOKEN = "6079809059:AAHrVlEzRUJ3-uZ6I4hQTVADpTQTFwRykfo"
OWNER_ID = 1427023555

# الأسعار
PRICES = {
    10: 650,   # 10 ثواني = 650 نجمة (~$8)
    29: 850,   # 29 ثانية = 850 نجمة (~$11)
}

# ============== قاعدة البيانات ==============
DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bot_database.db")

def init_db():
    # حذف قاعدة البيانات القديمة إذا كانت موجودة (لإصلاح مشاكل الهيكل)
    if os.path.exists(DB_PATH):
        try:
            conn_check = sqlite3.connect(DB_PATH)
            c_check = conn_check.cursor()
            c_check.execute("PRAGMA table_info(orders)")
            columns = [col[1] for col in c_check.fetchall()]
            conn_check.close()
            # إذا العمود duration موجود بدون default صحيح، نحذف ونعيد
            if 'duration' in columns:
                conn_test = sqlite3.connect(DB_PATH)
                try:
                    conn_test.execute("INSERT INTO orders (user_id, username, first_name, status) VALUES (0, 'test', 'test', 'test')")
                    conn_test.execute("DELETE FROM orders WHERE user_id = 0 AND username = 'test'")
                    conn_test.commit()
                except Exception:
                    conn_test.close()
                    os.remove(DB_PATH)
                else:
                    conn_test.close()
        except Exception:
            os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            first_name TEXT,
            duration INTEGER DEFAULT 0,
            stars_paid INTEGER DEFAULT 0,
            photo_file_id TEXT,
            video_file_id TEXT,
            video_url TEXT,
            status TEXT DEFAULT 'pending_photo',
            result_video_file_id TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            completed_at TIMESTAMP
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            total_orders INTEGER DEFAULT 0,
            total_stars_spent INTEGER DEFAULT 0,
            joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

# ============== تسجيل الأحداث ==============
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# ============== حالات المستخدم ==============
user_states = {}

# ============== رابط حساب المستخدم ==============
def user_link(user):
    """إنشاء رابط لحساب المستخدم"""
    name = user.first_name or "مستخدم"
    if user.username:
        return f"[{name}](https://t.me/{user.username})"
    else:
        return f"[{name}](tg://user?id={user.id})"

# ================================================================
#                     أوامر المستخدم
# ================================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    # تسجيل المستخدم
    conn = get_db()
    conn.execute(
        "INSERT OR IGNORE INTO users (user_id, username, first_name) VALUES (?, ?, ?)",
        (user.id, user.username, user.first_name)
    )
    conn.execute(
        "UPDATE users SET username = ?, first_name = ? WHERE user_id = ?",
        (user.username, user.first_name, user.id)
    )
    conn.commit()
    conn.close()

    keyboard = [
        [InlineKeyboardButton("🎬 طلب فيديو جديد", callback_data="new_order")],
        [InlineKeyboardButton("📋 طلباتي", callback_data="my_orders")],
        [InlineKeyboardButton("📞 للتواصل", url="https://t.me/GenshimImpact")],
    ]

    welcome_text = (
        f"مرحباً {user.first_name}! 👋\n\n"
        "🎬 *بوت تصميم فيديوات اطفال*\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "📋 *طريقة الاستخدام:*\n\n"
        "1️⃣ أرسل صورة الطفل 📸\n"
        "2️⃣ أرسل فيديو الحركة المرجعي 🎥\n"
        "3️⃣ ادفع بنجوم تلكرام ⭐\n"
        "4️⃣ انتظر 15 الى 20 دقيقة وسنرسل لك الفيديو! ✨\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "💰 *الأسعار:*\n"
        f"• 10 ثواني = {PRICES[10]} ⭐\n"
        f"• 29 ثانية (فيديو كامل) = {PRICES[29]} ⭐\n\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "📱 *حسابنا على انستقرام (لنسخ رابط الفيديو):*\n"
        "[اضغط هنا](https://www.instagram.com/aymanhasan44?igsh=NGd0dnhyY3gyM2kw)\n\n"
        "اضغط الزر لبدء طلب جديد 👇"
    )

    await update.message.reply_text(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def cancel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """فقط للمالك"""
    user = update.effective_user
    if user.id != OWNER_ID:
        await update.message.reply_text("اضغط /start لبدء طلب جديد.")
        return
    if user.id in user_states:
        del user_states[user.id]
        await update.message.reply_text("❌ تم الإلغاء.")
    else:
        await update.message.reply_text("ما عندك شيء حالياً.")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("للتواصل: @GenshimImpact")


# ================================================================
#                     أوامر المالك
# ================================================================

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """قائمة المالك الرئيسية"""
    user = update.effective_user
    if user.id != OWNER_ID:
        return

    conn = get_db()
    processing = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'processing'").fetchone()[0]
    completed = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'completed'").fetchone()[0]
    total = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    total_stars = conn.execute("SELECT COALESCE(SUM(stars_paid), 0) FROM orders WHERE status IN ('processing', 'completed')").fetchone()[0]
    conn.close()

    keyboard = [
        [InlineKeyboardButton(f"📋 الطلبات المعلقة ({processing})", callback_data="admin_pending")],
        [InlineKeyboardButton("✅ الطلبات المكتملة", callback_data="admin_completed")],
        [InlineKeyboardButton("🗑 حذف جميع الطلبات المكتملة", callback_data="admin_delete_all_completed")],
        [InlineKeyboardButton("📊 الإحصائيات", callback_data="admin_stats")],
    ]

    text = (
        "👑 *لوحة تحكم المالك*\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"👥 المستخدمين: {total_users}\n"
        f"📦 إجمالي الطلبات: {total}\n"
        f"⚙️ قيد المعالجة: {processing}\n"
        f"✅ مكتملة: {completed}\n"
        f"⭐ إجمالي النجوم: {total_stars}\n"
    )

    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))


async def done_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """أمر /done - لإرسال الفيديو النهائي للعميل"""
    user = update.effective_user
    if user.id != OWNER_ID:
        return

    if not context.args:
        await update.message.reply_text(
            "⚠️ استخدم الأمر هكذا:\n"
            "`/done رقم_الطلب`\n\n"
            "مثال: `/done 1`\n\n"
            "ثم أرسل الفيديو بعده.",
            parse_mode="Markdown",
        )
        return

    try:
        order_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("⚠️ رقم الطلب غير صحيح.")
        return

    conn = get_db()
    order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    conn.close()

    if not order:
        await update.message.reply_text(f"⚠️ الطلب #{order_id} غير موجود.")
        return

    if order["status"] == "completed":
        await update.message.reply_text(f"⚠️ الطلب #{order_id} مكتمل مسبقاً.")
        return

    if order["status"] != "processing":
        await update.message.reply_text(f"⚠️ الطلب #{order_id} لم يكتمل الدفع بعد.")
        return

    user_states[user.id] = {
        "action": "send_result",
        "order_id": order_id,
        "customer_id": order["user_id"],
        "customer_name": order["first_name"],
        "active": True,
    }

    await update.message.reply_text(
        f"📤 *الرد على طلب #{order_id}*\n"
        f"👤 العميل: {order['first_name']}\n\n"
        "أرسل الفيديو النهائي الآن 👇",
        parse_mode="Markdown",
    )


async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user.id != OWNER_ID:
        return

    if not context.args:
        await update.message.reply_text("استخدم: `/broadcast الرسالة`", parse_mode="Markdown")
        return

    message_text = " ".join(context.args)
    conn = get_db()
    users = conn.execute("SELECT user_id FROM users").fetchall()
    conn.close()

    sent = 0
    failed = 0
    for u in users:
        try:
            await context.bot.send_message(chat_id=u["user_id"], text=f"📢 {message_text}")
            sent += 1
        except Exception:
            failed += 1

    await update.message.reply_text(f"✅ تم الإرسال: {sent}\n❌ فشل: {failed}")


async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """عرض رصيد النجوم - للمالك فقط"""
    user = update.effective_user
    if user.id != OWNER_ID:
        return

    # رصيد النجوم من قاعدة البيانات
    conn = get_db()
    total_stars = conn.execute("SELECT COALESCE(SUM(stars_paid), 0) FROM orders WHERE stars_paid > 0").fetchone()[0]
    total_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE stars_paid > 0").fetchone()[0]
    pending_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'").fetchone()[0]
    completed_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'completed'").fetchone()[0]
    conn.close()

    # محاولة جلب رصيد النجوم الفعلي من Telegram API
    try:
        star_balance = await context.bot.get_star_transactions(limit=1)
        api_note = "✅ الاتصال بـ Telegram Stars ناجح"
    except Exception:
        api_note = "ℹ️ الرصيد الفعلي متاح عبر @BotFather أو fragment.com"

    text = (
        "💰 *رصيد النجوم*\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        f"⭐ إجمالي النجوم المستلمة: *{total_stars}* نجمة\n"
        f"📦 إجمالي الطلبات المدفوعة: *{total_orders}*\n"
        f"⏳ طلبات معلقة: *{pending_orders}*\n"
        f"✅ طلبات مكتملة: *{completed_orders}*\n\n"
        f"{api_note}\n\n"
        "💳 لسحب النجوم: fragment.com"
    )

    await update.message.reply_text(text, parse_mode="Markdown")


async def setprice_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """تعديل الأسعار - /setprice 10 50 29 100"""
    user = update.effective_user
    if user.id != OWNER_ID:
        return

    if not context.args or len(context.args) < 2:
        current = "\n".join([f"• {d} ثواني = {p} ⭐" for d, p in PRICES.items()])
        await update.message.reply_text(
            f"💰 *الأسعار الحالية:*\n{current}\n\n"
            "✏️ *لتعديل:*\n"
            "`/setprice 10 50 29 100`",
            parse_mode="Markdown",
        )
        return

    args = context.args
    changes = []
    i = 0
    while i < len(args) - 1:
        try:
            duration = int(args[i])
            price = int(args[i + 1])
            if duration in PRICES:
                PRICES[duration] = price
                changes.append(f"• {duration} ثواني = {price} ⭐")
            i += 2
        except ValueError:
            i += 1

    if changes:
        await update.message.reply_text("✅ *تم تحديث الأسعار:*\n" + "\n".join(changes), parse_mode="Markdown")
    else:
        await update.message.reply_text("⚠️ لم يتم تعديل أي سعر.")


# ================================================================
#                     معالجة الأزرار
# ================================================================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user = query.from_user
    data = query.data

    # ===== أزرار المستخدم =====

    if data == "new_order":
        # التحقق من وجود طلب نشط
        if user.id in user_states and user_states[user.id].get("active"):
            await query.edit_message_text(
                "⚠️ عندك طلب قيد التنفيذ.\n"
                "اضغط /cancel للإلغاء أو أكمل الطلب الحالي."
            )
            return

        # إنشاء طلب جديد
        conn = get_db()
        cursor = conn.execute(
            "INSERT INTO orders (user_id, username, first_name, status) VALUES (?, ?, ?, 'pending_photo')",
            (user.id, user.username, user.first_name)
        )
        order_id = cursor.lastrowid
        conn.commit()
        conn.close()

        user_states[user.id] = {
            "order_id": order_id,
            "step": "photo",
            "active": True,
        }

        await query.edit_message_text(
            f"🎬 *طلب جديد #{order_id}*\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            "📸 *الخطوة 1:* أرسل صورة الطفل\n\n"
            "• صورة واضحة للوجه\n"
            "• يفضل خلفية بسيطة\n\n"
            "أرسل الصورة الآن 👇",
            parse_mode="Markdown",
        )

    elif data == "my_orders":
        conn = get_db()
        orders = conn.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 10",
            (user.id,)
        ).fetchall()
        conn.close()

        if not orders:
            keyboard = [[InlineKeyboardButton("🎬 طلب فيديو جديد", callback_data="new_order")]]
            await query.edit_message_text(
                "📭 ما عندك طلبات.\n\nاضغط الزر لبدء طلب جديد!",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        status_map = {
            "pending_photo": "📸 بانتظار الصورة",
            "pending_video": "🎥 بانتظار الفيديو",
            "pending_payment": "💳 بانتظار الدفع",
            "processing": "⚙️ قيد المعالجة",
            "completed": "✅ مكتمل",
        }

        text = "📋 *طلباتك:*\n━━━━━━━━━━━━━━━━━━\n\n"
        for order in orders:
            status = status_map.get(order["status"], order["status"])
            text += f"🔹 طلب #{order['id']} | {order['duration'] or '?'}s | {status}\n"

        keyboard = [[InlineKeyboardButton("🎬 طلب جديد", callback_data="new_order")]]
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))

    # ===== أزرار الدفع (اختيار المدة) =====

    elif data.startswith("pay_"):
        duration = int(data.split("_")[1])
        stars = PRICES[duration]

        if user.id not in user_states or not user_states[user.id].get("active"):
            await query.edit_message_text("⚠️ انتهت الجلسة. اضغط /start لبدء طلب جديد.")
            return

        state = user_states[user.id]
        order_id = state["order_id"]

        # تحديث الطلب بالمدة
        conn = get_db()
        conn.execute("UPDATE orders SET duration = ?, stars_paid = ? WHERE id = ?", (duration, stars, order_id))
        conn.commit()
        conn.close()

        state["duration"] = duration
        state["stars"] = stars
        state["step"] = "payment"

        # إرسال فاتورة الدفع
        if duration == 29:
            title = "🎬 فيديو كامل - 29 ثانية"
            desc = f"طلب #{order_id}\nفيديو Motion Control كامل 29 ثانية"
        else:
            title = f"🎬 فيديو - {duration} ثواني"
            desc = f"طلب #{order_id}\nفيديو Motion Control بمدة {duration} ثواني"

        await context.bot.send_invoice(
            chat_id=user.id,
            title=title,
            description=desc,
            payload=json.dumps({"order_id": order_id, "duration": duration}),
            currency="XTR",
            prices=[LabeledPrice(label=f"فيديو {duration} ثانية", amount=stars)],
        )

    # ===== أزرار المالك =====

    elif data == "admin_pending":
        if user.id != OWNER_ID:
            return

        conn = get_db()
        orders = conn.execute(
            "SELECT * FROM orders WHERE status = 'processing' ORDER BY created_at ASC"
        ).fetchall()
        conn.close()

        if not orders:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("✅ لا توجد طلبات معلقة.", reply_markup=InlineKeyboardMarkup(keyboard))
            return

        text = "📋 *الطلبات المعلقة:*\n━━━━━━━━━━━━━━━━━━\n\n"
        buttons = []
        for order in orders:
            uname = f"@{order['username']}" if order['username'] else f"ID:{order['user_id']}"
            text += (
                f"🔸 *طلب #{order['id']}*\n"
                f"   👤 {order['first_name']} ({uname})\n"
                f"   ⏱ {order['duration']}s | ⭐ {order['stars_paid']}\n"
                f"   📅 {order['created_at']}\n\n"
            )
            buttons.append([
                InlineKeyboardButton(f"📤 رد على #{order['id']}", callback_data=f"admin_reply_{order['id']}"),
                InlineKeyboardButton(f"🗑 حذف #{order['id']}", callback_data=f"admin_delete_{order['id']}"),
            ])

        buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "admin_completed":
        if user.id != OWNER_ID:
            return

        conn = get_db()
        orders = conn.execute(
            "SELECT * FROM orders WHERE status = 'completed' ORDER BY completed_at DESC LIMIT 20"
        ).fetchall()
        conn.close()

        if not orders:
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text("📭 لا توجد طلبات مكتملة.", reply_markup=InlineKeyboardMarkup(keyboard))
            return

        text = "✅ *الطلبات المكتملة:*\n━━━━━━━━━━━━━━━━━━\n\n"
        buttons = []
        for order in orders:
            uname = f"@{order['username']}" if order['username'] else f"ID:{order['user_id']}"
            text += f"🔹 #{order['id']} | {order['first_name']} | {order['duration']}s | {order['completed_at']}\n"
            buttons.append([InlineKeyboardButton(f"🗑 حذف #{order['id']}", callback_data=f"admin_delete_{order['id']}")])

        buttons.append([InlineKeyboardButton("🗑 حذف جميع المكتملة", callback_data="admin_delete_all_completed")])
        buttons.append([InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")])
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "admin_stats":
        if user.id != OWNER_ID:
            return

        conn = get_db()
        total_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        completed = conn.execute("SELECT COUNT(*) FROM orders WHERE status='completed'").fetchone()[0]
        processing = conn.execute("SELECT COUNT(*) FROM orders WHERE status='processing'").fetchone()[0]
        total_stars = conn.execute("SELECT COALESCE(SUM(stars_paid), 0) FROM orders WHERE status IN ('processing', 'completed')").fetchone()[0]
        conn.close()

        keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
        await query.edit_message_text(
            "📊 *الإحصائيات:*\n"
            "━━━━━━━━━━━━━━━━━━\n\n"
            f"👥 المستخدمين: {total_users}\n"
            f"📦 إجمالي الطلبات: {total_orders}\n"
            f"⚙️ قيد المعالجة: {processing}\n"
            f"✅ مكتملة: {completed}\n"
            f"⭐ إجمالي النجوم: {total_stars}",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "admin_back":
        if user.id != OWNER_ID:
            return

        conn = get_db()
        processing = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'processing'").fetchone()[0]
        conn.close()

        keyboard = [
            [InlineKeyboardButton(f"📋 الطلبات المعلقة ({processing})", callback_data="admin_pending")],
            [InlineKeyboardButton("✅ الطلبات المكتملة", callback_data="admin_completed")],
            [InlineKeyboardButton("🗑 حذف جميع المكتملة", callback_data="admin_delete_all_completed")],
            [InlineKeyboardButton("📊 الإحصائيات", callback_data="admin_stats")],
        ]
        await query.edit_message_text(
            "👑 *لوحة تحكم المالك*\n━━━━━━━━━━━━━━━━━━",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data.startswith("admin_reply_"):
        if user.id != OWNER_ID:
            return

        order_id = int(data.split("_")[2])
        conn = get_db()
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        conn.close()

        if not order:
            await query.answer("الطلب غير موجود!", show_alert=True)
            return

        user_states[user.id] = {
            "action": "send_result",
            "order_id": order_id,
            "customer_id": order["user_id"],
            "customer_name": order["first_name"],
            "active": True,
        }

        await query.edit_message_text(
            f"📤 *الرد على طلب #{order_id}*\n"
            f"👤 العميل: {order['first_name']}\n\n"
            "أرسل الفيديو النهائي الآن 👇\n\n"
            "أو /cancel للإلغاء",
            parse_mode="Markdown",
        )

    elif data.startswith("admin_delete_"):
        if user.id != OWNER_ID:
            return

        if data == "admin_delete_all_completed":
            conn = get_db()
            deleted = conn.execute("DELETE FROM orders WHERE status = 'completed'").rowcount
            conn.commit()
            conn.close()
            await query.answer(f"تم حذف {deleted} طلب مكتمل!", show_alert=True)

            # تحديث الصفحة
            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text(
                f"🗑 *تم حذف {deleted} طلب مكتمل!*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        else:
            order_id = int(data.replace("admin_delete_", ""))
            conn = get_db()
            conn.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            conn.commit()
            conn.close()
            await query.answer(f"تم حذف الطلب #{order_id}!", show_alert=True)

            keyboard = [[InlineKeyboardButton("🔙 رجوع", callback_data="admin_back")]]
            await query.edit_message_text(
                f"🗑 *تم حذف الطلب #{order_id}!*",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )


# ================================================================
#                     معالجة الدفع
# ================================================================

async def pre_checkout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    await query.answer(ok=True)


async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    payment = update.message.successful_payment

    payload = json.loads(payment.invoice_payload)
    order_id = payload["order_id"]
    duration = payload["duration"]

    # تحديث الطلب
    conn = get_db()
    conn.execute(
        "UPDATE orders SET status = 'processing', duration = ?, stars_paid = ? WHERE id = ?",
        (duration, payment.total_amount, order_id)
    )
    conn.execute(
        "UPDATE users SET total_orders = total_orders + 1, total_stars_spent = total_stars_spent + ? WHERE user_id = ?",
        (payment.total_amount, user.id)
    )
    conn.commit()

    # جلب بيانات الطلب
    order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    conn.close()

    state = user_states.get(user.id, {})

    # إخبار المستخدم
    await update.message.reply_text(
        f"✅ *تم الدفع بنجاح!* ({payment.total_amount}⭐)\n\n"
        f"📋 طلب #{order_id}\n"
        f"⏱ المدة: {duration} ثانية\n\n"
        "⏳ *يرجى الانتظار 15 الى 20 دقيقة*\n"
        "سنرسل لك الفيديو فور جاهزيته! 🎬\n\n"
        "شكراً لثقتك بنا! ✨",
        parse_mode="Markdown",
    )

    # إشعار المالك
    try:
        uname = f"@{user.username}" if user.username else "بدون معرف"
        ulink = f"https://t.me/{user.username}" if user.username else f"tg://user?id={user.id}"
        link = user_link(user)

        await context.bot.send_message(
            chat_id=OWNER_ID,
            text=(
                "💰 *دفعة جديدة!*\n"
                "━━━━━━━━━━━━━━━━━━\n\n"
                f"👤 الاسم: {user.first_name}\n"
                f"🆔 المعرف: {uname}\n"
                f"🔢 الآيدي: `{user.id}`\n"
                f"🔗 رابط الحساب: {ulink}\n"
                f"⭐ المبلغ المدفوع: {payment.total_amount} نجمة\n\n"
                "━━━━━━━━━━━━━━━━━━\n\n"
                f"📋 طلب #{order_id}\n"
                f"⏱ المدة: {duration} ثانية\n\n"
                "📸🎥 الصورة والفيديو بالأسفل 👇\n\n"
                f"✏️ للرد: `/done {order_id}`"
            ),
            parse_mode="Markdown",
        )

        # إرسال الصورة مع رابط الحساب
        if order and order["photo_file_id"]:
            await context.bot.send_photo(
                chat_id=OWNER_ID,
                photo=order["photo_file_id"],
                caption=f"📸 صورة الطفل - طلب #{order_id}\n👤 {link}",
                parse_mode="Markdown",
            )

        # إرسال الفيديو أو الرابط
        if order and order["video_file_id"]:
            await context.bot.send_video(
                chat_id=OWNER_ID,
                video=order["video_file_id"],
                caption=f"🎥 فيديو الحركة المرجعي - طلب #{order_id}\n👤 {link}",
                parse_mode="Markdown",
            )
        elif order and order["video_url"]:
            await context.bot.send_message(
                chat_id=OWNER_ID,
                text=f"🎥 رابط فيديو الحركة - طلب #{order_id}\n👤 {link}\n\n🔗 {order['video_url']}",
                parse_mode="Markdown",
            )

    except Exception as e:
        logger.error(f"Failed to notify owner: {e}")

    # تنظيف حالة المستخدم
    if user.id in user_states:
        user_states[user.id]["active"] = False


# ================================================================
#                 معالجة الصور والفيديو والنصوص
# ================================================================

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    # المالك يرسل نتيجة
    if user.id == OWNER_ID and user.id in user_states and user_states[user.id].get("action") == "send_result":
        await update.message.reply_text("⚠️ أرسل *فيديو* وليس صورة!", parse_mode="Markdown")
        return

    # التحقق من حالة المستخدم
    if user.id not in user_states or not user_states[user.id].get("active"):
        # بدء طلب جديد تلقائياً عند إرسال صورة
        conn = get_db()
        cursor = conn.execute(
            "INSERT INTO orders (user_id, username, first_name, status) VALUES (?, ?, ?, 'pending_photo')",
            (user.id, user.username, user.first_name)
        )
        order_id = cursor.lastrowid
        conn.commit()
        conn.close()

        user_states[user.id] = {
            "order_id": order_id,
            "step": "photo",
            "active": True,
        }

    state = user_states[user.id]

    if state.get("step") != "photo":
        if state.get("step") == "video":
            await update.message.reply_text("⚠️ تم استلام الصورة مسبقاً.\nأرسل *فيديو* الحركة المرجعي أو رابطه الآن.", parse_mode="Markdown")
        elif state.get("step") == "payment":
            await update.message.reply_text("⚠️ يرجى إكمال الدفع أولاً بالضغط على أحد الأزرار أعلاه.")
        return

    photo = update.message.photo[-1]
    file_id = photo.file_id

    conn = get_db()
    conn.execute("UPDATE orders SET photo_file_id = ?, status = 'pending_video' WHERE id = ?", (file_id, state["order_id"]))
    conn.commit()
    conn.close()

    state["step"] = "video"
    state["photo_file_id"] = file_id

    await update.message.reply_text(
        "✅ *تم استلام صورة الطفل!*\n\n"
        "🎥 *الخطوة 2:* أرسل فيديو الحركة المرجعي\n\n"
        "• أرسل الفيديو مباشرة 📹\n"
        "• أو أرسل رابط الفيديو 🔗\n\n"
        "أرسل الآن 👇",
        parse_mode="Markdown",
    )


async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    # المالك يرسل نتيجة
    if user.id == OWNER_ID and user.id in user_states and user_states[user.id].get("action") == "send_result":
        state = user_states[user.id]
        order_id = state["order_id"]
        customer_id = state["customer_id"]

        video = update.message.video or update.message.document
        if not video:
            await update.message.reply_text("⚠️ أرسل فيديو صحيح!")
            return

        video_file_id = video.file_id

        conn = get_db()
        conn.execute(
            "UPDATE orders SET status = 'completed', result_video_file_id = ?, completed_at = ? WHERE id = ?",
            (video_file_id, datetime.now().isoformat(), order_id)
        )
        conn.commit()
        conn.close()

        try:
            await context.bot.send_message(
                chat_id=customer_id,
                text=(
                    f"🎉 *فيديوك جاهز!*\n\n"
                    f"📋 طلب #{order_id}\n"
                    "استمتع بالنتيجة! ✨"
                ),
                parse_mode="Markdown",
            )
            await context.bot.send_video(
                chat_id=customer_id,
                video=video_file_id,
                caption=f"🎬 فيديو Motion Control - طلب #{order_id}\n\nشكراً لاستخدامك البوت! ⭐\nاضغط /start لطلب جديد",
            )
            await update.message.reply_text(
                f"✅ تم إرسال الفيديو للعميل بنجاح!\n"
                f"طلب #{order_id} - مكتمل ✅"
            )
        except Exception as e:
            await update.message.reply_text(f"❌ فشل الإرسال: {e}")

        del user_states[user.id]
        return

    # المستخدم العادي
    if user.id not in user_states or not user_states[user.id].get("active"):
        await update.message.reply_text("اضغط /start لبدء طلب جديد أولاً.")
        return

    state = user_states[user.id]

    if state.get("step") != "video":
        if state.get("step") == "photo":
            await update.message.reply_text("⚠️ أرسل *صورة* الطفل أولاً.", parse_mode="Markdown")
        elif state.get("step") == "payment":
            await update.message.reply_text("⚠️ يرجى إكمال الدفع أولاً.")
        return

    video = update.message.video
    if not video:
        await update.message.reply_text("⚠️ أرسل فيديو صحيح.")
        return

    file_id = video.file_id

    conn = get_db()
    conn.execute("UPDATE orders SET video_file_id = ?, status = 'pending_payment' WHERE id = ?", (file_id, state["order_id"]))
    conn.commit()
    conn.close()

    state["step"] = "payment"
    state["video_file_id"] = file_id

    # عرض أزرار الدفع
    keyboard = [
        [InlineKeyboardButton(f"⭐ 10 ثواني - {PRICES[10]} نجمة (~$8)", callback_data="pay_10")],
        [InlineKeyboardButton(f"⭐ 29 ثانية (فيديو كامل) - {PRICES[29]} نجمة (~$11)", callback_data="pay_29")],
        [InlineKeyboardButton("━━━━━━━━━━━━━━━━━━", callback_data="ignore")],
        [InlineKeyboardButton("🎁 الدفع ببطاقة Binance $10 USDT", callback_data="pay_binance_10")],
        [InlineKeyboardButton("🎁 الدفع ببطاقة Binance $15 USDT", callback_data="pay_binance_29")],
        [InlineKeyboardButton("🛒 شراء بطاقة Binance من G2A", url="https://www.g2a.com/binance-gift-card-10-usdt-key-i10000301475008")],
    ]

    await update.message.reply_text(
        "✅ *تم استلام الفيديو!*\n\n"
        "💳 *الخطوة 3:* اختر طريقة الدفع\n"
        "━━━━━━━━━━━━━━━━━━\n\n"
        "⭐ *الخيار 1:* الدفع بنجوم تلكرام\n"
        "🎁 *الخيار 2:* الدفع ببطاقة Binance USDT\n\n"
        "اختر المدة وطريقة الدفع 👇",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    doc = update.message.document

    if not doc:
        return

    # المالك يرسل ملف فيديو كنتيجة
    if user.id == OWNER_ID and user.id in user_states and user_states[user.id].get("action") == "send_result":
        if doc.mime_type and (doc.mime_type.startswith("video/") or doc.file_name.endswith(('.mp4', '.mov', '.avi'))):
            # محاكاة كأنه فيديو
            class FakeVideo:
                def __init__(self, d):
                    self.file_id = d.file_id
                    self.file_unique_id = d.file_unique_id
            update.message.video = FakeVideo(doc)
            await handle_video(update, context)
            return

    # المستخدم يرسل ملف فيديو
    if user.id in user_states and user_states[user.id].get("step") == "video":
        if doc.mime_type and (doc.mime_type.startswith("video/") or (doc.file_name and doc.file_name.endswith(('.mp4', '.mov', '.avi')))):
            class FakeVideo:
                def __init__(self, d):
                    self.file_id = d.file_id
                    self.file_unique_id = d.file_unique_id
            update.message.video = FakeVideo(doc)
            await handle_video(update, context)
            return

    await update.message.reply_text("⚠️ أرسل صورة أو فيديو حسب الخطوة المطلوبة.")


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text.strip()

    # المالك
    if user.id == OWNER_ID and user.id in user_states and user_states[user.id].get("action") == "send_result":
        await update.message.reply_text("⚠️ أرسل *فيديو* وليس نص!", parse_mode="Markdown")
        return

    if user.id not in user_states or not user_states[user.id].get("active"):
        keyboard = [[InlineKeyboardButton("🎬 طلب فيديو جديد", callback_data="new_order")]]
        await update.message.reply_text(
            "مرحباً! 👋\nاضغط الزر لبدء طلب فيديو جديد",
            reply_markup=InlineKeyboardMarkup(keyboard),
        )
        return

    state = user_states[user.id]

    # استلام كود بطاقة Binance
    if state.get("step") == "binance_code":
        code = text.strip()
        order_id = state["order_id"]
        binance_price = state.get("binance_price", "$10")
        duration = state.get("duration", 10)

        # تحديث الطلب
        conn = get_db()
        conn.execute(
            "UPDATE orders SET status = 'processing', stars_paid = 0 WHERE id = ?",
            (order_id,)
        )
        order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
        conn.commit()
        conn.close()

        state["step"] = "done"
        state["active"] = False

        # إخبار المستخدم
        await update.message.reply_text(
            f"✅ *تم استلام الكود!*\n\n"
            f"📋 طلب #{order_id}\n"
            f"⏱ المدة: {duration} ثانية\n\n"
            "⏳ *يرجى الانتظار 15 الى 20 دقيقة*\n"
            "سنرسل لك الفيديو فور جاهزيته! 🎬\n\n"
            "شكراً لثقتك بنا! ✨",
            parse_mode="Markdown",
        )

        # إشعار المالك
        try:
            uname = f"@{user.username}" if user.username else "بدون معرف"
            ulink = f"https://t.me/{user.username}" if user.username else f"tg://user?id={user.id}"
            link = user_link(user)

            await context.bot.send_message(
                chat_id=OWNER_ID,
                text=(
                    "🎁 *دفعة Binance جديدة!*\n"
                    "━━━━━━━━━━━━━━━━━━\n\n"
                    f"👤 الاسم: {user.first_name}\n"
                    f"🆔 المعرف: {uname}\n"
                    f"🔢 الآيدي: `{user.id}`\n"
                    f"🔗 رابط الحساب: {ulink}\n"
                    f"💰 طريقة الدفع: Binance Gift Card\n"
                    f"💵 المبلغ: {binance_price} USDT\n"
                    f"🗒 كود البطاقة: `{code}`\n\n"
                    "━━━━━━━━━━━━━━━━━━\n\n"
                    f"📋 طلب #{order_id}\n"
                    f"⏱ المدة: {duration} ثانية\n\n"
                    "⚠️ *تحقق من الكود قبل بدء العمل!*\n\n"
                    "📸🎥 الصورة والفيديو بالأسفل 👇\n\n"
                    f"✏️ للرد: `/done {order_id}`"
                ),
                parse_mode="Markdown",
            )

            # إرسال الصورة
            if order and order["photo_file_id"]:
                await context.bot.send_photo(
                    chat_id=OWNER_ID,
                    photo=order["photo_file_id"],
                    caption=f"📸 صورة الطفل - طلب #{order_id}\n👤 {link}",
                    parse_mode="Markdown",
                )

            # إرسال الفيديو
            if order and order["video_file_id"]:
                await context.bot.send_video(
                    chat_id=OWNER_ID,
                    video=order["video_file_id"],
                    caption=f"🎥 فيديو الحركة - طلب #{order_id}\n👤 {link}",
                    parse_mode="Markdown",
                )
            elif order and order["video_url"]:
                await context.bot.send_message(
                    chat_id=OWNER_ID,
                    text=f"🎥 رابط فيديو الحركة - طلب #{order_id}\n👤 {link}\n\n🔗 {order['video_url']}",
                    parse_mode="Markdown",
                )

        except Exception as e:
            logger.error(f"Failed to notify owner about binance payment: {e}")
        return

    if state.get("step") == "video":
        # التحقق إذا أرسل رابط فيديو
        if text.startswith("http://") or text.startswith("https://"):
            conn = get_db()
            conn.execute("UPDATE orders SET video_url = ?, status = 'pending_payment' WHERE id = ?", (text, state["order_id"]))
            conn.commit()
            conn.close()

            state["step"] = "payment"
            state["video_url"] = text

            # عرض أزرار الدفع
            keyboard = [
                [InlineKeyboardButton(f"⭐ 10 ثواني - {PRICES[10]} نجمة (~$8)", callback_data="pay_10")],
                [InlineKeyboardButton(f"⭐ 29 ثانية (فيديو كامل) - {PRICES[29]} نجمة (~$11)", callback_data="pay_29")],
                [InlineKeyboardButton("━━━━━━━━━━━━━━━━━━", callback_data="ignore")],
                [InlineKeyboardButton("🎁 الدفع ببطاقة Binance $10 USDT", callback_data="pay_binance_10")],
                [InlineKeyboardButton("🎁 الدفع ببطاقة Binance $15 USDT", callback_data="pay_binance_29")],
                [InlineKeyboardButton("🛒 شراء بطاقة Binance من G2A", url="https://www.g2a.com/binance-gift-card-10-usdt-key-i10000301475008")],
            ]

            await update.message.reply_text(
                "✅ *تم استلام رابط الفيديو!*\n\n"
                "💳 *الخطوة 3:* اختر طريقة الدفع\n"
                "━━━━━━━━━━━━━━━━━━\n\n"
                "⭐ *الخيار 1:* الدفع بنجوم تلكرام\n"
                "🎁 *الخيار 2:* الدفع ببطاقة Binance USDT\n\n"
                "اختر المدة وطريقة الدفع 👇",
                parse_mode="Markdown",
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
        else:
            await update.message.reply_text(
                "🎥 أرسل *فيديو* الحركة المرجعي أو *رابط* الفيديو (يبدأ بـ http)\n\n"
                "مثال: https://example.com/video.mp4",
                parse_mode="Markdown",
            )
    elif state.get("step") == "photo":
        await update.message.reply_text("📸 أرسل *صورة* الطفل الآن.", parse_mode="Markdown")
    elif state.get("step") == "payment":
        await update.message.reply_text("⚠️ يرجى إكمال الدفع بالضغط على أحد الأزرار أعلاه.")
    else:
        await update.message.reply_text("اضغط /start لبدء طلب جديد.")


# ================================================================
#                     تشغيل البوت
# ================================================================

async def post_init(application: Application):
    commands = [
        BotCommand("start", "🏠 القائمة الرئيسية"),
    ]
    await application.bot.set_my_commands(commands)


def main():
    init_db()

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    # أوامر المستخدم
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("cancel", cancel_command))
    app.add_handler(CommandHandler("help", help_command))

    # أوامر المالك
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("done", done_command))
    app.add_handler(CommandHandler("broadcast", broadcast_command))
    app.add_handler(CommandHandler("setprice", setprice_command))
    app.add_handler(CommandHandler("balance", balance_command))

    # أزرار
    app.add_handler(CallbackQueryHandler(button_callback))

    # الدفع
    app.add_handler(PreCheckoutQueryHandler(pre_checkout_callback))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    # الوسائط
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VIDEO, handle_video))
    app.add_handler(MessageHandler(filters.Document.ALL, handle_document))

    # النصوص
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))

    logger.info("🚀 Bot is starting...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
