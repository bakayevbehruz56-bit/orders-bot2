import os

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    Update,
)
from telegram.error import BadRequest
from telegram.ext import (
    ApplicationBuilder,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
OWNER_ID = None

PRODUCTS = {
    1: {"name": "Telefon chexoli", "desc": "Yumshoq, mustahkam va chiroyli chexol.", "price": 100000, "emoji": "📱"},
    2: {"name": "Simsiz quloqchin", "desc": "Stereo ovoz, uzoq batareya, Bluetooth.", "price": 250000, "emoji": "🎧"},
    3: {"name": "Powerbank 20000 mAh", "desc": "Telefonni 3–4 marta to‘liq quvvatlaydi.", "price": 300000, "emoji": "🔋"},
    4: {"name": "Smart-soat", "desc": "Puls, bildirishnomalar va sport rejimi.", "price": 450000, "emoji": "⌚"},
}


def catalog_keyboard() -> InlineKeyboardMarkup:
    rows = []
    for pid, p in PRODUCTS.items():
        rows.append([InlineKeyboardButton(f"{p['emoji']} {p['name']} — {p['price']:,} so‘m".replace(",", " "), callback_data=f"product:{pid}")])
    rows.append([InlineKeyboardButton("🛒 Savat", callback_data="cart")])
    return InlineKeyboardMarkup(rows)


def main_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛍 Katalog", callback_data="catalog"), InlineKeyboardButton("🛒 Savat", callback_data="cart")],
        [InlineKeyboardButton("ℹ️ Do‘kon haqida", callback_data="about")],
    ])


def back_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⬅️ Katalog", callback_data="catalog"), InlineKeyboardButton("🛒 Savat", callback_data="cart")]
    ])


def cart_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Buyurtma berish", callback_data="checkout")],
        [InlineKeyboardButton("🗑 Savatni tozalash", callback_data="clear")],
        [InlineKeyboardButton("⬅️ Katalog", callback_data="catalog")],
    ])


def cart_text(context: ContextTypes.DEFAULT_TYPE) -> tuple[str, int]:
    cart = context.user_data.get("cart", {})
    if not cart:
        return "🛒 Savat bo‘sh.\n\nKatalogdan mahsulot tanlang.", 0
    lines = ["🛒 Savatingiz:\n"]
    total = 0
    for pid, qty in cart.items():
        p = PRODUCTS[pid]
        subtotal = p["price"] * qty
        total += subtotal
        lines.append(f"{p['emoji']} {p['name']} × {qty} = {subtotal:,} so‘m".replace(",", " "))
    lines.append(f"\n💰 Jami: {total:,} so‘m".replace(",", " "))
    return "\n".join(lines), total


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    global OWNER_ID
    user = update.effective_user
    if user and OWNER_ID is None:
        OWNER_ID = user.id
        print(f"[OK] OWNER_ID = {OWNER_ID}")

    context.user_data.setdefault("cart", {})
    context.user_data["checkout_stage"] = None

    text = "👋 Xush kelibsiz!\n\nMahsulot tanlash uchun katalogni oching."
    if update.message:
        await update.message.reply_text(text, reply_markup=main_keyboard())
    elif update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=main_keyboard())


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query:
        return
    try:
        await query.answer()
    except BadRequest:
        pass

    data = query.data or ""
    context.user_data.setdefault("cart", {})

    try:
        if data == "catalog":
            context.user_data["checkout_stage"] = None
            await query.edit_message_text("🛍 Katalog\n\nMahsulotni bosing:", reply_markup=catalog_keyboard())

        elif data == "about":
            await query.edit_message_text(
                "ℹ️ Do‘kon haqida\n\nBu demo do‘kon. Bu yerda mahsulotlar, savat va buyurtma qanday ishlashini ko‘rishingiz mumkin.\n\nTovarni savatga qo‘shib, buyurtma bering.",
                reply_markup=back_keyboard(),
            )

        elif data.startswith("product:"):
            pid = int(data.split(":")[1])
            p = PRODUCTS[pid]
            text = f"{p['emoji']} {p['name']}\n\n{p['desc']}\n\n💰 Narx: {p['price']:,} so‘m".replace(",", " ")
            kb = InlineKeyboardMarkup([
                [InlineKeyboardButton("➕ Savatga qo‘shish", callback_data=f"add:{pid}")],
                [InlineKeyboardButton("⬅️ Katalog", callback_data="catalog"), InlineKeyboardButton("🛒 Savat", callback_data="cart")],
            ])
            await query.edit_message_text(text, reply_markup=kb)

        elif data.startswith("add:"):
            pid = int(data.split(":")[1])
            cart = context.user_data["cart"]
            cart[pid] = cart.get(pid, 0) + 1
            p = PRODUCTS[pid]
            await query.edit_message_text(f"✅ Qo‘shildi: {p['emoji']} {p['name']}\n\nSavatda jami: {sum(cart.values())} dona.", reply_markup=back_keyboard())

        elif data == "cart":
            context.user_data["checkout_stage"] = None
            text, _ = cart_text(context)
            kb = cart_keyboard() if context.user_data.get("cart") else back_keyboard()
            await query.edit_message_text(text, reply_markup=kb)

        elif data == "clear":
            context.user_data["cart"] = {}
            await query.edit_message_text("🗑 Savat tozalandi.", reply_markup=back_keyboard())

        elif data == "checkout":
            if not context.user_data.get("cart"):
                await query.edit_message_text("🛒 Savat bo‘sh. Avval mahsulot tanlang.", reply_markup=back_keyboard())
                return
            context.user_data["checkout_stage"] = "name"
            await query.edit_message_text("✅ Buyurtmani rasmiylashtiramiz.\n\nIsmingizni yozing:", reply_markup=back_keyboard())
    except BadRequest:
        pass


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return

    stage = context.user_data.get("checkout_stage")

    if stage == "name":
        context.user_data["order_name"] = update.message.text.strip()
        context.user_data["checkout_stage"] = "phone"
        await update.message.reply_text(
            "Rahmat! Endi telefon raqamingizni yuboring:",
            reply_markup=ReplyKeyboardMarkup(
                [[KeyboardButton("📱 Telefonni yuborish", request_contact=True)]],
                resize_keyboard=True, one_time_keyboard=True,
            ),
        )
        return

    if stage == "phone":
        context.user_data["order_phone"] = update.message.text.strip()
        context.user_data["checkout_stage"] = "address"
        await update.message.reply_text("Yetkazib berish manzilini yozing:", reply_markup=ReplyKeyboardRemove())
        return

    if stage == "address":
        context.user_data["order_address"] = update.message.text.strip()
        cart = context.user_data.get("cart", {})
        text_cart, total = cart_text(context)
        user = update.effective_user
        order_text = (
            "📥 Yangi buyurtma!\n\n"
            f"{text_cart}\n\n"
            f"👤 Ism: {context.user_data.get('order_name', '-')}\n"
            f"📞 Telefon: {context.user_data.get('order_phone', '-')}\n"
            f"🏠 Manzil: {context.user_data.get('order_address', '-')}\n"
            f"🆔 @{user.username if user and user.username else '—'}"
        )
        if OWNER_ID:
            try:
                await context.bot.send_message(chat_id=OWNER_ID, text=order_text)
                print(f"[OK] Buyurtma yuborildi {OWNER_ID}, jami {total}")
            except Exception as e:
                print(f"[ОШИБКА] Buyurtma yuborilmadi: {e}")

        context.user_data["cart"] = {}
        context.user_data["checkout_stage"] = None
        await update.message.reply_text(
            "✅ Buyurtmangiz qabul qilindi! Tez orada siz bilan bog‘lanamiz.",
            reply_markup=main_keyboard(),
        )
        return

    await update.message.reply_text("Tugmalardan foydalaning yoki /start ni bosing.", reply_markup=main_keyboard())


async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.user_data.get("checkout_stage") != "phone":
        return
    if update.message and update.message.contact:
        context.user_data["order_phone"] = update.message.contact.phone_number
    context.user_data["checkout_stage"] = "address"
    await update.message.reply_text(
        "Yetkazib berish manzilini yozing:",
        reply_markup=ReplyKeyboardRemove(),
    )


async def handle_phone_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if context.user_data.get("checkout_stage") == "phone":
        context.user_data["order_phone"] = update.message.text.strip()
        context.user_data["checkout_stage"] = "address"
        await update.message.reply_text("Yetkazib berish manzilini yozing:", reply_markup=ReplyKeyboardRemove())


def build_app():
    if not TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN задалмаган")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(CallbackQueryHandler(button_handler))
    return app


if __name__ == "__main__":
    import asyncio
    print("Do‘kon boti ishga tushdi... Ctrl+C — to‘xtatish")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    build_app().run_polling()
