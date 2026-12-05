import asyncio
from telegram import Update, ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters, CallbackQueryHandler
from config import BOT_TOKEN, ADMIN_ID, FLOOD_LIMIT, FLOOD_WINDOW
from database import init_db, add_rule, del_rule, get_rules, log_violation, get_stats, increment_warning, reset_warnings, get_warnings
from filters import check_flood, check_repeat, check_rules, check_links
from ai_moderation import analyze
import time

init_db()

# хранилище капч
pending_captcha = {}

# базовые правила по ТЗ
for w in ["казино", "заработок без вложений", "крипта", "ставка"]:
    add_rule(w, "delete_warn", "word")
add_rule("link", "delete_check", "link")

async def moderate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.effective_message
    if not msg or not msg.text: return
    user = update.effective_user
    chat = update.effective_chat

    if user.id == ADMIN_ID: return
    if chat.type not in ("group", "supergroup"): return

    text = msg.text

    # 1. флуд
    if check_flood(user.id, FLOOD_LIMIT, FLOOD_WINDOW):
        await msg.delete()
        await context.bot.restrict_chat_member(chat.id, user.id, ChatPermissions(can_send_messages=False), until_date=int(time.time())+300)
        log_violation(user.id, user.username, "flood", "mute_5m")
        return

    # 2. повторы
    if check_repeat(user.id, text):
        await msg.delete()
        log_violation(user.id, user.username, "repeat", "delete")
        return

    # 3. правила
    rules = get_rules()
    pattern, action = check_rules(text, rules)
    if pattern:
        await apply_action(update, context, pattern, action)
        return

    # 4. ИИ для сложных случаев
    if len(text) > 15:
        ai = analyze(text)
        if ai["label"] == "toxic" and ai["score"] > 0.8:
            await msg.delete()
            await msg.reply_text(f"⚠️ @{user.username or user.id}, сообщение удалено (ИИ: токсичность)")
            log_violation(user.id, user.username, "ai_toxic", "delete")

async def apply_action(update, context, pattern, action):
    msg = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    await msg.delete()
    log_violation(user.id, user.username, pattern, action)


        # 3 предупреждения = автобан
        cnt = increment_warning(user.id)
        if cnt >= 3:
            await context.bot.ban_chat_member(chat.id, user.id)
            await context.bot.send_message(chat.id, f"🚫 @{user.username or user.id} получил автобан за 3 предупреждения")
            reset_warnings(user.id)
            return

    msg = update.effective_message
    user = update.effective_user
    chat = update.effective_chat
    await msg.delete()
    log_violation(user.id, user.username, pattern, action)

    if "warn" in action:
        await context.bot.send_message(chat.id, f"⚠️ @{user.username or user.id}, нарушение: {pattern}")
    if "mute" in action:
        await context.bot.restrict_chat_member(chat.id, user.id, ChatPermissions(can_send_messages=False), until_date=int(time.time())+600)
    if "ban" in action:
        await context.bot.ban_chat_member(chat.id, user.id)
    if "check" in action:
        await context.bot.send_message(ADMIN_ID, f"Проверка: @{user.username} — {pattern}: {msg.text[:200]}")

# Команды админа
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("PERSPECTIVA ANTI-SPAM активен. Чат под защитой.")

async def addword(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    if len(context.args) < 1: return
    word = " ".join(context.args)
    add_rule(word, "delete_warn", "word")
    await update.message.reply_text(f"✅ Добавлено: {word}")

async def delword(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID: return
    word = " ".join(context.args)
    del_rule(word)
    await update.message.reply_text(f"🗑 Удалено: {word}")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    total = get_stats()
    await update.message.reply_text(f"📊 Нарушений зафиксировано: {total}")

async def rules(update: Update, context: ContextTypes.DEFAULT_TYPE):
    rs = get_rules()
    txt = "\n".join([f"• {p} → {a}" for p,a,t in rs]) or "Правил нет"
    await update.message.reply_text(f"Правила:\n{txt}")



# === ИНТЕРЕСНАЯ КАПЧА ДЛЯ WILDBERRIES ===
async def welcome_new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    for member in update.message.new_chat_members:
        if member.is_bot: continue
        chat_id = update.effective_chat.id
        # мутим до прохождения
        await context.bot.restrict_chat_member(chat_id, member.id, ChatPermissions(can_send_messages=False))
        # создаем капчу: выбери коробку WB
        options = ["📦 WB", "📦 Ozon", "📦 Яндекс", "📦 СберМега"]
        import random
        random.shuffle(options)
        correct = "📦 WB"
        keyboard = [[InlineKeyboardButton(opt, callback_data=f"captcha_{member.id}_{opt}")] for opt in options]
        msg = await update.message.reply_text(
            f"Привет, {member.mention_html()}! 👋

Чат «Екатеринбург — Перспективная» защищен.

<b>Выбери правильную коробку Wildberries за 60 сек:</b>",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="HTML"
        )
        pending_captcha[member.id] = {"chat_id": chat_id, "msg_id": msg.message_id, "correct": correct, "tries": 0}
        # таймер
        context.job_queue.run_once(captcha_timeout, 60, data={"user_id": member.id, "chat_id": chat_id, "msg_id": msg.message_id}, name=f"captcha_{member.id}")

async def captcha_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split("_", 2)
    if len(data) < 3: return
    _, user_id, choice = data
    user_id = int(user_id)
    if query.from_user.id != user_id: 
        await query.answer("Это не твоя капча!", show_alert=True)
        return
    cap = pending_captcha.get(user_id)
    if not cap: return
    if choice == cap["correct"]:
        # прошел
        await context.bot.restrict_chat_member(cap["chat_id"], user_id, ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_polls=True, can_send_other_messages=True))
        await context.bot.delete_message(cap["chat_id"], cap["msg_id"])
        await context.bot.send_message(cap["chat_id"], f"✅ {query.from_user.mention_html()} прошел проверку! Добро пожаловать в Перспективу.", parse_mode="HTML")
        pending_captcha.pop(user_id, None)
        # удаляем задачу
        for job in context.job_queue.get_jobs_by_name(f"captcha_{user_id}"):
            job.schedule_removal()
    else:
        cap["tries"] += 1
        if cap["tries"] >= 2:
            await context.bot.ban_chat_member(cap["chat_id"], user_id)
            await context.bot.delete_message(cap["chat_id"], cap["msg_id"])
            await context.bot.send_message(cap["chat_id"], f"❌ {query.from_user.mention_html()} не прошел капчу и удален.", parse_mode="HTML")
            pending_captcha.pop(user_id, None)
        else:
            await query.answer("Неверно! Попробуй еще раз.", show_alert=True)

async def captcha_timeout(context: ContextTypes.DEFAULT_TYPE):
    data = context.job.data
    user_id = data["user_id"]
    if user_id in pending_captcha:
        await context.bot.ban_chat_member(data["chat_id"], user_id)
        try:
            await context.bot.delete_message(data["chat_id"], data["msg_id"])
        except: pass
        await context.bot.send_message(data["chat_id"], f"⌛ Пользователь не прошел капчу за 60 сек и удален.")
        pending_captcha.pop(user_id, None)

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addword", addword))
    app.add_handler(CommandHandler("delword", delword))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("rules", rules))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, moderate))
    app.add_handler(MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, welcome_new))
    app.add_handler(CallbackQueryHandler(captcha_button, pattern=r'^captcha_'))
    print("PERSPECTIVA ANTI-SPAM запущен")
    app.run_polling()

if __name__ == "__main__":
    main()
