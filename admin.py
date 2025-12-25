from telegram import Update
from telegram.ext import ContextTypes

from config import ADMIN_CHAT_ID
from database import Database

_db = Database()


def _is_admin(update: Update) -> bool:
    if ADMIN_CHAT_ID is None or update.effective_user is None:
        return False
    return str(update.effective_user.id) == str(ADMIN_CHAT_ID)


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not _is_admin(update):
        await update.message.reply_text("⛔ Admin only.")
        return

    await update.message.reply_text(
        "Admin commands 🛠️:\n"
        "/pending - show pending items\n"
        "/approve_comment <CMTID>\n"
        "/approve_confession <CNFID>\n"
        "/reply <ticket_id> <message>" 
    )


async def view_pending(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not _is_admin(update):
        await update.message.reply_text("Admin only.")
        return

    comments = _db.get_pending_comments()
    confessions = _db.get_pending_confessions()
    tickets = _db.get_pending_admin_messages()

    lines = ["Pending 📥:"]
    lines.append(f"Comments: {len(comments)}")
    for (comment_id, text, ts, user_code, display_name) in comments[:10]:
        lines.append(f"- {comment_id} from {user_code} ({ts})")
    lines.append(f"Confessions: {len(confessions)}")
    for (conf_id, text, ts, is_anon, user_code, display_name) in confessions[:10]:
        lines.append(f"- {conf_id} from {user_code} ({ts})")
    lines.append(f"Tickets: {len(tickets)}")
    for (ticket_id, text, ts, user_code, display_name) in tickets[:10]:
        lines.append(f"- #{ticket_id} from {user_code} ({ts})")

    await update.message.reply_text("\n".join(lines))


async def approve_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not _is_admin(update):
        await update.message.reply_text("Admin only.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /approve_comment CMTXXXXXXXX ✅")
        return

    comment_id = context.args[0].upper()
    _db.approve_comment(comment_id)
    await update.message.reply_text(f"✅ Approved comment {comment_id}.")


async def approve_confession(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not _is_admin(update):
        await update.message.reply_text("Admin only.")
        return

    if not context.args:
        await update.message.reply_text("Usage: /approve_confession CNFXXXXXXXX ✅")
        return

    conf_id = context.args[0].upper()
    _db.approve_confession(conf_id)
    await update.message.reply_text(f"✅ Approved confession {conf_id}.")


async def reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not _is_admin(update):
        await update.message.reply_text("Admin only.")
        return

    if len(context.args) < 2:
        await update.message.reply_text("Usage: /reply <ticket_id> <message> ✉️")
        return

    try:
        ticket_id = int(context.args[0])
    except ValueError:
        await update.message.reply_text("ticket_id must be a number 🔢")
        return

    reply_text = " ".join(context.args[1:]).strip()
    user_telegram_id = _db.get_admin_ticket_user_telegram_id(ticket_id)
    if user_telegram_id is None:
        await update.message.reply_text(f"❌ Ticket #{ticket_id} not found.")
        return

    _db.reply_to_admin_message(ticket_id, reply_text)
    await context.bot.send_message(
        chat_id=int(user_telegram_id),
        text=f"📩 Admin reply to your ticket #{ticket_id}:\n\n{reply_text}",
    )
    await update.message.reply_text(f"✅ Replied to ticket #{ticket_id} and sent to user.")
