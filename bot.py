#!/usr/bin/env python3
"""
🌿 Telegram Bot: Персональна діагностика стану
"""
import html
import logging
import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ConversationHandler,
    filters, ContextTypes
)

# ═══════════════════════════════════════════════════════════
#  НАЛАШТУВАННЯ — замінити на свої значення
# ═══════════════════════════════════════════════════════════
BOT_TOKEN     = os.getenv("BOT_TOKEN", "ВАШ_ТОКЕН_ТУТ")
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "ВАШ_CHAT_ID_ТУТ")
PDF_PATH      = os.getenv("PDF_PATH", "gift.pdf")   # файл PDF у тій же папці

# ── File ID відеокружечків (як отримати — читай README) ──
VIDEO_NOTE_1 = os.getenv("VIDEO_NOTE_1", "")   # екран привітання
VIDEO_NOTE_2 = os.getenv("VIDEO_NOTE_2", "")   # екран завершення

# ── File ID голосових повідомлень ──
VOICE_AFTER_Q1 = os.getenv("VOICE_AFTER_Q1", "")   # після питання 1
VOICE_AFTER_Q3 = os.getenv("VOICE_AFTER_Q3", "")   # після питання 3

# ═══════════════════════════════════════════════════════════

logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
log = logging.getLogger(__name__)

# ── Стани розмови ────────────────────────────────────────
(S1, NAME, S3, Q1, Q1X, Q2, Q3, Q4, Q5, Q6, Q7, Q7X, GIFT) = range(13)

# ── Варіанти відповідей ──────────────────────────────────
OPT_Q1 = [
    "😴 Постійна втома, важко прокидатися",
    "⚖️ Зайва вага, яка «стоїть»",
    "🫃 Проблеми з травленням (здуття, важкість, закрепи)",
    "💅 Проблеми зі шкірою, волоссям або нігтями",
    "🌸 Гормональні зміни, ПМС, зниження лібідо",
    "🤕 Головний біль, запаморочення, коливання тиску",
    "🍭 Постійна тяга до солодкого або перекусів",
    "✏️ Інше",
]
OPT_Q3 = [
    "📅 Стабільний графік, достатньо часу на відпочинок",
    "💼 Багато роботи, часто не вистачає часу на себе",
    "🔥 Постійний стрес і високе навантаження",
    "📵 Робота майже без вихідних",
    "👶 Маленькі діти / догляд за родиною",
]
OPT_Q4 = [
    "🪑 Рухаюсь мало, сидяча робота",
    "🏋️ Регулярна фізична активність (зал / тренування)",
    "🚶 Багато рухаюсь без тренувань (7 000+ кроків)",
    "🥇 Професійно займаюсь спортом",
]
OPT_Q6 = [
    "⚡ Відчути більше енергії",
    "⚖️ Безпечно знижувати вагу",
    "🫃 Покращити роботу травлення",
    "💧 Зменшити набряки",
    "✨ Покращити стан шкіри, волосся або нігтів",
    "🎯 Інше",
]
OPT_Q7 = [
    "🤰 Вагітність",
    "🍼 Лактація",
    "💉 Діабет",
    "🦋 Захворювання щитоподібної залози",
    "❤️ Гіпертонія",
    "✏️ Інше",
    "✅ Нічого з переліченого",
]


# ═══════════════════════════════════════════════════════════
#  ДОПОМІЖНІ ФУНКЦІЇ
# ═══════════════════════════════════════════════════════════

def cb_kb(options, selected: set, done="✅ Далі") -> InlineKeyboardMarkup:
    """Клавіатура з чекбоксами (множинний вибір)."""
    rows = [
        [InlineKeyboardButton(
            ("☑️ " if i in selected else "☐ ") + opt,
            callback_data=f"ms_{i}"
        )]
        for i, opt in enumerate(options)
    ]
    rows.append([InlineKeyboardButton(done, callback_data="ms_done")])
    return InlineKeyboardMarkup(rows)


def single_kb(options, prefix) -> InlineKeyboardMarkup:
    """Клавіатура з одиночним вибором."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(opt, callback_data=f"{prefix}_{i}")]
        for i, opt in enumerate(options)
    ])


def fmt(lst) -> str:
    return "\n".join(f"  • {x}" for x in lst) if lst else "  —"


async def send_video_note(bot, chat_id: int, file_id: str, fallback_text: str):
    """Надсилає відеокружечок або текст-заглушку якщо file_id не вказано."""
    if file_id:
        await bot.send_video_note(chat_id, file_id)
    else:
        await bot.send_message(chat_id, f"🎥 _{fallback_text}_", parse_mode="Markdown")


async def send_voice(bot, chat_id: int, file_id: str, fallback_text: str):
    """Надсилає голосове або текст-заглушку якщо file_id не вказано."""
    if file_id:
        await bot.send_voice(chat_id, file_id)
    else:
        await bot.send_message(chat_id, f"🎤 _{fallback_text}_", parse_mode="Markdown")


def _esc(x) -> str:
    """Екранує спецсимволи HTML, щоб довільний текст користувача не ламав parse_mode."""
    if x is None or x == "":
        return "—"
    return html.escape(str(x))


async def notify_admin(bot, data: dict):
    """Надсилає анкету адміну."""
    a = data
    u = a.get("tg_user", {})

    name    = _esc(a.get('name'))
    username = _esc(u.get('username'))
    uid     = _esc(u.get('id'))
    q1x     = html.escape(str(a['q1x'])) if a.get('q1x') else ""
    q2      = _esc(a.get('q2'))
    q4      = _esc(a.get('q4'))
    q5      = _esc(a.get('q5'))
    q6      = _esc(a.get('q6'))
    q7x     = html.escape(str(a['q7x'])) if a.get('q7x') else ""

    text = (
        f"📋 <b>НОВА АНКЕТА</b>\n\n"
        f"👤 <b>Ім'я / вік:</b> {name}\n"
        f"📲 <b>Telegram:</b> @{username} | ID: <code>{uid}</code>\n\n"
        f"❓ <b>Що турбує:</b>\n{fmt(a.get('q1', []))}\n"
        + (f"  📝 Уточнення: {q1x}\n" if q1x else "") +
        f"\n⏱ <b>Тривалість симптомів:</b> {q2}\n\n"
        f"🗓 <b>Ритм життя:</b>\n{fmt(a.get('q3', []))}\n\n"
        f"🏃 <b>Активність:</b> {q4}\n\n"
        f"📝 <b>Додатково:</b> {q5}\n\n"
        f"🎯 <b>Бажаний результат:</b> {q6}\n\n"
        f"🏥 <b>Стани / захворювання:</b>\n{fmt(a.get('q7', []))}\n"
        + (f"  📝 Уточнення: {q7x}" if q7x else "")
    )
    try:
        await bot.send_message(ADMIN_CHAT_ID, text, parse_mode="HTML")
    except Exception as e:
        log.error("Помилка надсилання адміну: %s", e)


# ═══════════════════════════════════════════════════════════
#  ХЕНДЛЕРИ — ЕКРАНИ ТА ПИТАННЯ
# ═══════════════════════════════════════════════════════════

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Екран 1 — привітання."""
    ctx.user_data.clear()
    ctx.user_data['a'] = {
        'tg_user': {
            'id': update.effective_user.id,
            'username': update.effective_user.username or '',
        }
    }
    chat_id = update.effective_chat.id

    await send_video_note(
        ctx.bot, chat_id, VIDEO_NOTE_1,
        "Привіт ❤️ Я Валентина. Дуже рада, що ти тут."
    )
    await update.message.reply_text(
        "Перед тим як рекомендувати будь-яку програму відновлення, "
        "мені важливо трохи зрозуміти твій стан.\n\n"
        "Я підготувала коротку діагностику — вона займе *~3 хвилини*.\n\n"
        "Після цього я особисто перегляну твої відповіді та підберу рішення саме для тебе.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🌿 Почати", callback_data="go_start")
        ]])
    )
    return S1


async def s1_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Натиснуто 'Почати' → запитуємо ім'я."""
    q = update.callback_query
    await q.answer()
    await q.edit_message_text(
        "А як звуть тебе? І скільки тобі років?\n\n✍️ _Наприклад: Марія, 32_",
        parse_mode="Markdown"
    )
    return NAME


async def on_name(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Отримано ім'я та вік → проміжний екран."""
    ctx.user_data['a']['name'] = update.message.text
    await update.message.reply_text(
        "Я не працюю за шаблоном і не рекомендую однакові рішення всім.\n\n"
        "Кілька простих запитань допоможуть зрозуміти:\n"
        "✔️ що зараз впливає на твоє самопочуття\n"
        "✔️ які фактори можуть бути причиною\n"
        "✔️ яка підтримка буде найбільш доречною саме зараз",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Добре", callback_data="go_q1")
        ]])
    )
    return S3


async def s3_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Натиснуто 'Добре' → Питання 1."""
    q = update.callback_query
    await q.answer()
    ctx.user_data['q1_sel'] = set()
    await q.edit_message_text(
        "❓ *Питання 1 / 7*\n\nЩо зараз турбує тебе найбільше?\n"
        "_Можна обрати кілька варіантів_",
        parse_mode="Markdown",
        reply_markup=cb_kb(OPT_Q1, set())
    )
    return Q1


# ── Питання 1 (множинний вибір) ─────────────────────────

async def q1_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    sel = ctx.user_data.setdefault('q1_sel', set())

    if q.data == "ms_done":
        if not sel:
            await q.answer("⚠️ Обери хоча б один варіант", show_alert=True)
            return Q1
        ctx.user_data['a']['q1'] = [OPT_Q1[i] for i in sorted(sel)]

        if (len(OPT_Q1) - 1) in sel:   # обрано "Інше"
            await q.edit_message_text("✍️ Коротко опиши, що саме тебе турбує:")
            return Q1X

        await q.edit_message_text("Дякую ❤️ Вже маю перше уявлення про твою ситуацію.")
        await send_voice(
            ctx.bot, q.message.chat_id, VOICE_AFTER_Q1,
            "Дякую ❤️ Вже маю перше уявлення. Тепер хочу зрозуміти, як давно це триває."
        )
        await _show_q2(q.message, ctx)
        return Q2

    i = int(q.data.split("_", 1)[1])
    sel.symmetric_difference_update({i})
    await q.edit_message_reply_markup(reply_markup=cb_kb(OPT_Q1, sel))
    return Q1


async def q1x(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Текст для 'Інше' в Q1."""
    ctx.user_data['a']['q1x'] = update.message.text
    await send_voice(
        ctx.bot, update.effective_chat.id, VOICE_AFTER_Q1,
        "Дякую ❤️ Вже маю перше уявлення. Тепер хочу зрозуміти, як давно це триває."
    )
    await _show_q2(update.message, ctx)
    return Q2


# ── Питання 2 ───────────────────────────────────────────

async def _show_q2(msg, ctx):
    await msg.reply_text(
        "❓ *Питання 2 / 7*\n\nЯк давно ти помічаєш ці симптоми?",
        parse_mode="Markdown",
        reply_markup=single_kb(
            ["До 1 місяця", "Від 1 до 6 місяців", "Більше 6 місяців", "Уже кілька років"],
            "q2"
        )
    )


async def q2_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    opts = ["До 1 місяця", "Від 1 до 6 місяців", "Більше 6 місяців", "Уже кілька років"]
    ctx.user_data['a']['q2'] = opts[int(q.data.split("_", 1)[1])]
    ctx.user_data['q3_sel'] = set()
    await q.edit_message_text(
        "❓ *Питання 3 / 7*\n\nЯкий зараз твій звичний ритм життя?\n"
        "_Можна вибрати кілька варіантів_",
        parse_mode="Markdown",
        reply_markup=cb_kb(OPT_Q3, set())
    )
    return Q3


# ── Питання 3 (множинний вибір) ─────────────────────────

async def q3_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    sel = ctx.user_data.setdefault('q3_sel', set())

    if q.data == "ms_done":
        if not sel:
            await q.answer("⚠️ Обери хоча б один варіант", show_alert=True)
            return Q3
        ctx.user_data['a']['q3'] = [OPT_Q3[i] for i in sorted(sel)]
        await q.edit_message_text("Дякую ❤️ Спосіб життя дуже впливає на самопочуття.")
        await send_voice(
            ctx.bot, q.message.chat_id, VOICE_AFTER_Q3,
            "Дякую ❤️ Спосіб життя дуже сильно впливає на наше самопочуття. Залишилося ще кілька питань."
        )
        await q.message.reply_text(
            "❓ *Питання 4 / 7*\n\nА як щодо твоєї активності?",
            parse_mode="Markdown",
            reply_markup=single_kb(OPT_Q4, "q4")
        )
        return Q4

    i = int(q.data.split("_", 1)[1])
    sel.symmetric_difference_update({i})
    await q.edit_message_reply_markup(reply_markup=cb_kb(OPT_Q3, sel))
    return Q3


# ── Питання 4 ───────────────────────────────────────────

async def q4_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    ctx.user_data['a']['q4'] = OPT_Q4[int(q.data.split("_", 1)[1])]
    await q.edit_message_text(
        "❓ *Питання 5 / 7*\n\nЧи є ще щось, про що мені важливо знати?\n\n"
        "_Наприклад: набряки, біль у суглобах, алергії, інші симптоми..._\n\n"
        "✍️ Напиши або натисни кнопку нижче:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Нічого додати", callback_data="q5_skip")
        ]])
    )
    return Q5


# ── Питання 5 (текст або пропуск) ───────────────────────

async def q5_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data['a']['q5'] = update.message.text
    await update.message.reply_text(
        "❓ *Питання 6 / 7*\n\nЯкого результату хочеш досягти за найближчі 30 днів?",
        parse_mode="Markdown",
        reply_markup=single_kb(OPT_Q6, "q6")
    )
    return Q6


async def q5_skip(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    ctx.user_data['a']['q5'] = "Нічого додати"
    await q.edit_message_text(
        "❓ *Питання 6 / 7*\n\nЯкого результату хочеш досягти за найближчі 30 днів?",
        parse_mode="Markdown",
        reply_markup=single_kb(OPT_Q6, "q6")
    )
    return Q6


# ── Питання 6 ───────────────────────────────────────────

async def q6_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    ctx.user_data['a']['q6'] = OPT_Q6[int(q.data.split("_", 1)[1])]
    ctx.user_data['q7_sel'] = set()
    await q.edit_message_text(
        "❓ *Питання 7 / 7*\n\nЧи є зараз стани або захворювання, які важливо врахувати?\n"
        "_Можна обрати декілька_",
        parse_mode="Markdown",
        reply_markup=cb_kb(OPT_Q7, set())
    )
    return Q7


# ── Питання 7 (множинний вибір) ─────────────────────────

async def q7_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    sel = ctx.user_data.setdefault('q7_sel', set())

    if q.data == "ms_done":
        if not sel:
            await q.answer("⚠️ Обери хоча б один варіант", show_alert=True)
            return Q7
        ctx.user_data['a']['q7'] = [OPT_Q7[i] for i in sorted(sel)]

        if 5 in sel:    # обрано "Інше"
            await q.edit_message_text("✍️ Будь ласка, опиши:")
            return Q7X

        await _finish(q, ctx)
        return GIFT

    i = int(q.data.split("_", 1)[1])
    sel.symmetric_difference_update({i})
    await q.edit_message_reply_markup(reply_markup=cb_kb(OPT_Q7, sel))
    return Q7


async def q7x(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    """Текст для 'Інше' в Q7 → завершення."""
    ctx.user_data['a']['q7x'] = update.message.text
    await _finish_msg(update.message, ctx)
    return GIFT


# ── Завершення анкети ────────────────────────────────────

async def _finish(q, ctx):
    """Завершення через callback."""
    chat_id = q.message.chat_id
    await q.edit_message_text("Дякую ❤️ Отримала всю необхідну інформацію!")
    await send_video_note(
        ctx.bot, chat_id, VIDEO_NOTE_2,
        "Дякую ❤️ Я вже отримала всю необхідну інформацію. "
        "Тепер я особисто перегляну твою анкету. "
        "Для мене важливо рекомендувати лише те, що дійсно підійде саме тобі. "
        "Це може зайняти до 24 годин."
    )
    await notify_admin(ctx.bot, ctx.user_data['a'])
    await q.message.reply_text(
        "🎁 *Подарунок для тебе!*\n\n"
        "Поки я переглядаю твої відповіді — ось невеликий матеріал, "
        "який допоможе полегшити твій ранок простими та зрозумілими діями.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Отримати подарунок 🎁", callback_data="gift")
        ]])
    )


async def _finish_msg(msg, ctx):
    """Завершення через звичайне повідомлення."""
    await send_video_note(
        ctx.bot, msg.chat_id, VIDEO_NOTE_2,
        "Дякую ❤️ Я вже отримала всю необхідну інформацію. "
        "Тепер я особисто перегляну твою анкету. "
        "Для мене важливо рекомендувати лише те, що дійсно підійде саме тобі. "
        "Це може зайняти до 24 годин."
    )
    await notify_admin(ctx.bot, ctx.user_data['a'])
    await msg.reply_text(
        "🎁 *Подарунок для тебе!*\n\n"
        "Поки я переглядаю твої відповіді — ось невеликий матеріал, "
        "який допоможе полегшити твій ранок простими та зрозумілими діями.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("Отримати подарунок 🎁", callback_data="gift")
        ]])
    )


# ── Подарунок (PDF) ──────────────────────────────────────

async def gift_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    try:
        with open(PDF_PATH, "rb") as f:
            await q.message.reply_document(
                f,
                filename="Ранковий_ритуал.pdf",
                caption="🌿 Ось твій подарунок! Бажаю натхнення ❤️"
            )
    except FileNotFoundError:
        await q.message.reply_text(
            "🌿 Подарунок готується — надішлю його особисто разом з рекомендаціями ❤️"
        )
    await q.message.reply_text(
        "❤️ Дякую за довіру.\n"
        "Я зв'яжуся з тобою після аналізу анкети.\n\n"
        "Гарного дня 🌿"
    )
    return ConversationHandler.END


# ── Допоміжна команда для отримання file_id ─────────────

async def cmd_getid(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """
    Пересилає відеокружечок або голосове боту → бот відповідає file_id.
    Використовуй тільки ти (адмін), щоб дізнатися file_id медіафайлів.
    """
    msg = update.message
    if msg.video_note:
        await msg.reply_text(f"📹 VIDEO_NOTE file_id:\n`{msg.video_note.file_id}`",
                             parse_mode="Markdown")
    elif msg.voice:
        await msg.reply_text(f"🎤 VOICE file_id:\n`{msg.voice.file_id}`",
                             parse_mode="Markdown")
    else:
        await msg.reply_text("Надішли відеокружечок або голосове — отримаєш file_id.")


async def cmd_cancel(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text("Діагностику зупинено. Напиши /start щоб почати знову.")
    return ConversationHandler.END


# ═══════════════════════════════════════════════════════════
#  ЗАПУСК БОТА
# ═══════════════════════════════════════════════════════════

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", cmd_start)],
        states={
            S1:   [CallbackQueryHandler(s1_cb,   pattern="^go_start$")],
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, on_name)],
            S3:   [CallbackQueryHandler(s3_cb,   pattern="^go_q1$")],
            Q1:   [CallbackQueryHandler(q1_cb,   pattern="^ms_")],
            Q1X:  [MessageHandler(filters.TEXT & ~filters.COMMAND, q1x)],
            Q2:   [CallbackQueryHandler(q2_cb,   pattern="^q2_")],
            Q3:   [CallbackQueryHandler(q3_cb,   pattern="^ms_")],
            Q4:   [CallbackQueryHandler(q4_cb,   pattern="^q4_")],
            Q5:   [
                MessageHandler(filters.TEXT & ~filters.COMMAND, q5_text),
                CallbackQueryHandler(q5_skip, pattern="^q5_skip$"),
            ],
            Q6:   [CallbackQueryHandler(q6_cb,   pattern="^q6_")],
            Q7:   [CallbackQueryHandler(q7_cb,   pattern="^ms_")],
            Q7X:  [MessageHandler(filters.TEXT & ~filters.COMMAND, q7x)],
            GIFT: [CallbackQueryHandler(gift_cb, pattern="^gift$")],
        },
        fallbacks=[CommandHandler("cancel", cmd_cancel)],
        allow_reentry=True,
    )

    app.add_handler(conv)
    app.add_handler(MessageHandler(
        filters.VIDEO_NOTE | filters.VOICE, cmd_getid
    ))

    log.info("🤖 Бот запущено!")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
