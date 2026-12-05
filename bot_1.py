import asyncio
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, MessageHandler, CommandHandler, ContextTypes, filters
from config import BOT_TOKEN, ADMIN_ID, FLOOD_LIMIT, FLOOD_WINDOW
from database import init_db, add_rule, del_rule, get_rules, log_violation, get_stats
from filters import check_flood, check_repeat, check_rules, check_links
from ai_moderation import analyze
import time

init_db()

# базовые правила по ТЗ
for w in ["казино", "заработок без вложений", "крипта", "ставка"]:
    add_rule(w, "delete_warn", "word")
# АВТОМУТ ЗА ССЫЛКИ — по твоему запросу
add_rule("link", "delete_mute_warn", "link")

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

    if "warn" in action:
        reason = "ссылки запрещены — автомут 15 мин" if pattern=="link" else f"нарушение: {pattern}"
        await context.bot.send_message(chat.id, f"⚠️ @{user.username or user.id}, {reason}")
    if "mute" in action:
        # для ссылок мут 15 минут, для остального 10 минут
        duration = 900 if "link" in pattern else 600
        await context.bot.restrict_chat_member(chat.id, user.id, ChatPermissions(can_send_messages=False), until_date=int(time.time())+duration)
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

def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("addword", addword))
    app.add_handler(CommandHandler("delword", delword))
    app.add_handler(CommandHandler("stats", stats))
    app.add_handler(CommandHandler("rules", rules))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, moderate))
    print("PERSPECTIVA ANTI-SPAM запущен")
    app.run_polling()

if __name__ == "__main__":
    main()
