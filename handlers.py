import re
from typing import Optional

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import ContextTypes

from config import (
    ADMIN_CHAT_ID,
    COMMENT_CHANNEL_ID,
    CONFESS_CHANNEL_ID,
    CHANNEL_NAME,
    BOT_LINK,
    COMMANDS,
    MAX_COMMENT_LENGTH,
    MAX_CONFESSION_LENGTH,
)
from database import Database

_db = Database()

# Keys used in context.user_data
_PENDING_ACTION = "pending_action"  # "comment" | "confess" | "contact" | None
_PENDING_CONFESSION_ID = "pending_confession_id"  # for confession comments
_CHAT_TARGET_PUBLIC_NO = "chat_target_public_no"  # int


def _main_menu_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("🤫 Confess", callback_data="menu:confess")],
            [InlineKeyboardButton("👤 Profile", callback_data="menu:profile"), InlineKeyboardButton("🆘 Contact Admin", callback_data="menu:contact")],
            [InlineKeyboardButton("📜 Rules", callback_data="menu:rules"), InlineKeyboardButton("ℹ️ About", callback_data="menu:about")],
            [InlineKeyboardButton("💌 Chat", callback_data="menu:chat")],
        ]
    )


def _reply_menu_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        [
            ["🤫 Confess"],
            ["👤 Profile", "🆘 Contact Admin"],
            ["📜 Rules", "ℹ️ About"],
            ["💌 Chat", "🧭 Menu"],
        ],
        resize_keyboard=True,
    )


async def _send_profile(chat_id: int, telegram_id: int, context: ContextTypes.DEFAULT_TYPE):
    u = _db.get_user_by_telegram_id(telegram_id)
    if not u:
        await context.bot.send_message(chat_id=chat_id, text="You are not registered. Use /start.")
        return

    (
        user_id,
        telegram_id,
        username,
        display_name,
        user_code,
        public_no,
        registration_date,
        is_banned,
        is_admin,
        bio,
        reputation,
    ) = u

    username_line = f"@{username}" if username else "-"
    public_no_text = f"#{public_no}" if public_no is not None else "#?"
    await context.bot.send_message(
        chat_id=chat_id,
        text=(
            "Your profile 👤:\n"
            f"- User: {public_no_text}\n"
            f"- Name: {display_name or '-'}\n"
            f"- Username: {username_line}\n"
            f"- Bio: {bio or '-'}\n"
            f"- Reputation: {reputation}\n"
            f"- Registered: {registration_date}\n\n"
            "Profile actions ✏️:\n"
            "Send `name: Your Name` to set display name\n"
            "Send `bio: your bio` to set bio"
        ),
        reply_markup=_profile_keyboard(),
    )


async def _prompt_action(chat_id: int, context: ContextTypes.DEFAULT_TYPE, action: str):
    context.user_data[_PENDING_ACTION] = action
    if action != "confession_comment":
        context.user_data.pop(_PENDING_CONFESSION_ID, None)

    if action == "comment":
        await context.bot.send_message(
            chat_id=chat_id,
            text=(
                "Send your comment text now 💬\n"
                "You can optionally reply to a comment ID using: `replyto: CMTXXXXXXXX your text` ↩️"
            ),
        )
        return

    if action == "confess":
        await context.bot.send_message(chat_id=chat_id, text="Send your confession text now 🤫 (anonymous).")
        return

    if action == "contact":
        await context.bot.send_message(chat_id=chat_id, text="Send your message to admin 🆘")
        return

    if action == "confession_comment":
        conf_id = context.user_data.get(_PENDING_CONFESSION_ID)
        await context.bot.send_message(chat_id=chat_id, text=f"Send your comment for {conf_id} 💬")
        return


def _profile_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton("✏️ Edit Name", callback_data="profile:edit_name"), InlineKeyboardButton("📝 Edit Bio", callback_data="profile:edit_bio")],
            [InlineKeyboardButton("⬅️ Back", callback_data="menu:home")],
        ]
    )


def _is_admin(telegram_id: int) -> bool:
    if ADMIN_CHAT_ID is None:
        return False
    return str(telegram_id) == str(ADMIN_CHAT_ID)


def _truncate(text: str, max_len: int) -> str:
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "…"


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if user is None or update.message is None:
        return

    user_id, user_code = _db.register_user(
        telegram_id=user.id,
        username=user.username,
        display_name=user.full_name,
    )

    public_no = _db.get_public_no(user.id)
    public_no_text = f"#{public_no}" if public_no is not None else "#?"

    if context.args:
        payload = (context.args[0] or "").strip()
        if payload.startswith("c_"):
            conf_id = payload[2:]
            if conf_id:
                conf_no = _db.get_confession_public_no(conf_id)
                conf_no_text = f"#{conf_no}" if conf_no is not None else conf_id
                context.user_data[_PENDING_CONFESSION_ID] = conf_id
                await context.bot.send_message(
                    chat_id=user.id,
                    text=f"💬 Comment on Confession {conf_no_text}\nSend your comment text now:",
                )
                await _prompt_action(chat_id=user.id, context=context, action="confession_comment")
                return
        if payload.startswith("v_"):
            conf_id = payload[2:]
            if conf_id:
                conf_no = _db.get_confession_public_no(conf_id)
                conf_no_text = f"#{conf_no}" if conf_no is not None else conf_id
                rows = _db.get_confession_comments(conf_id, limit=20)
                if not rows:
                    await update.message.reply_text(f"No comments yet for Confession {conf_no_text} 👀")
                else:
                    lines = [f"Comments for Confession {conf_no_text} 👀:"]
                    for (cid, ctext, ts) in rows:
                        lines.append(f"- {cid} ({ts})")
                        lines.append(f"  {_truncate(ctext, 160)}")
                    await update.message.reply_text("\n".join(lines))
                return

    await update.message.reply_text(
        f"{CHANNEL_NAME} 🎭\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "Welcome 👋\n\n"
        "Share your thoughts safely and respectfully.\n\n"
        f"Your user number 🆔: {public_no_text}\n\n"
        "Quick actions ⚡\n"
        "- /confess 🤫  Send an anonymous confession\n"
        "- /profile 👤  View/update your profile\n"
        "- /contact 🆘  Contact admin\n\n"
        "Info ℹ️\n"
        "- /rules 📜  Read the rules\n"
        "- /about ℹ️  About this bot\n"
        "- /help ❓  All commands",
        reply_markup=_reply_menu_keyboard(),
    )


async def menu_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    await update.message.reply_text("Main menu 🧭", reply_markup=_reply_menu_keyboard())


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return

    lines = ["Commands 🧭:"]
    for k, v in COMMANDS.items():
        lines.append(f"/{k} - {v}")
    await update.message.reply_text("\n".join(lines))


async def view_comment_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Usage: /view_comment CMTXXXXXXXX")
        return
    comment_id = context.args[0].upper()
    row = _db.get_comment(comment_id)
    if not row:
        await update.message.reply_text("Not found.")
        return
    text, user_id, ts, is_approved, is_posted, reply_to, likes = row
    await update.message.reply_text(
        f"Comment 💬 {comment_id}\n"
        f"- Time: {ts}\n"
        f"- Approved: {bool(is_approved)}\n"
        f"- Posted: {bool(is_posted)}\n"
        f"- Reply to: {reply_to or '-'}\n"
        f"- Likes: {likes}\n\n"
        f"{text}"
    )


async def view_confession_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if not context.args:
        await update.message.reply_text("Usage: /view_confession CNFXXXXXXXX")
        return
    confession_id = context.args[0].upper()
    row = _db.get_confession(confession_id)
    if not row:
        await update.message.reply_text("Not found.")
        return
    text, user_id, ts, is_approved, is_posted, likes, is_anonymous = row
    await update.message.reply_text(
        f"Confession 🤫 {confession_id}\n"
        f"- Time: {ts}\n"
        f"- Approved: {bool(is_approved)}\n"
        f"- Posted: {bool(is_posted)}\n"
        f"- Likes: {likes}\n\n"
        f"{text}"
    )


async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None or update.effective_user is None:
        return

    u = _db.get_user_by_telegram_id(update.effective_user.id)
    if not u:
        await update.message.reply_text("You are not registered. Use /start.")
        return

    (
        user_id,
        telegram_id,
        username,
        display_name,
        user_code,
        public_no,
        registration_date,
        is_banned,
        is_admin,
        bio,
        reputation,
    ) = u

    username_line = f"@{username}" if username else "-"
    public_no_text = f"#{public_no}" if public_no is not None else "#?"
    await update.message.reply_text(
        "Your profile 👤:\n"
        f"- User: {public_no_text}\n"
        f"- Name: {display_name or '-'}\n"
        f"- Username: {username_line}\n"
        f"- Bio: {bio or '-'}\n"
        f"- Reputation: {reputation}\n"
        f"- Registered: {registration_date}\n\n"
        "Profile actions ✏️:\n"
        "Send `name: Your Name` to set display name\n"
        "Send `bio: your bio` to set bio",
        reply_markup=_profile_keyboard(),
    )


async def rules_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    await update.message.reply_text(
        "Rules 📜:\n"
        "1) No hate / harassment.\n"
        "2) No doxxing / personal data.\n"
        "3) No illegal content.\n"
        "4) Admin may reject content." 
    )


async def about_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    await update.message.reply_text(
        "About ℹ️:\n"
        "This bot provides:\n"
        "- User profiles\n"
        "- Comments with IDs\n"
        "- Anonymous confessions\n"
        "- Admin contact & reply" 
    )


async def comment_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    context.user_data[_PENDING_ACTION] = "comment"
    context.user_data.pop(_PENDING_CONFESSION_ID, None)
    await update.message.reply_text(
        "Send your comment text now 💬\n"
        "You can optionally reply to a comment ID using: `replyto: CMTXXXXXXXX your text` ↩️"
    )


async def confess_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    context.user_data[_PENDING_ACTION] = "confess"
    context.user_data.pop(_PENDING_CONFESSION_ID, None)
    await update.message.reply_text("Send your confession text now 🤫 (anonymous).")


async def contact_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    context.user_data[_PENDING_ACTION] = "contact"
    context.user_data.pop(_PENDING_CONFESSION_ID, None)
    await update.message.reply_text("Send your message to admin 🆘")


async def chat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    if context.args:
        raw = (context.args[0] or "").strip()
        m = re.match(r"^#?(\d+)$", raw)
        if not m:
            await update.message.reply_text("Usage: /chat #<number> 💌")
            return
        target_no = int(m.group(1))
        target_user = _db.get_user_by_public_no(target_no)
        if not target_user:
            await update.message.reply_text("User not found ❌")
            return
        context.user_data[_CHAT_TARGET_PUBLIC_NO] = target_no
        await update.message.reply_text(f"Chat started with #{target_no} 💌\nSend your message now. Use /stopchat to stop.")
        return

    await update.message.reply_text(
        "To chat with someone, send: `chat: #<number> your message`\n"
        "Example: `chat: #12 hi` 💌\n\n"
        "Or start a session: `/chat #12` and then send normal messages.\n"
        "Use /stopchat to stop.",
    )


async def stopchat_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None:
        return
    context.user_data.pop(_CHAT_TARGET_PUBLIC_NO, None)
    await update.message.reply_text("Chat stopped ✅")


async def my_comments_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None or update.effective_user is None:
        return

    u = _db.get_user_by_telegram_id(update.effective_user.id)
    if not u:
        await update.message.reply_text("Use /start first.")
        return

    user_id = u[0]
    rows = _db.get_user_comments(user_id)
    if not rows:
        await update.message.reply_text("No comments yet.")
        return

    lines = ["Your comments 💬:"]
    for (comment_id, text, ts, is_approved, is_posted, likes) in rows[:10]:
        lines.append(f"- {comment_id} ({ts}) likes={likes} approved={bool(is_approved)}")
        lines.append(f"  {_truncate(text, 120)}")
    await update.message.reply_text("\n".join(lines))


async def my_confessions_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None or update.effective_user is None:
        return

    u = _db.get_user_by_telegram_id(update.effective_user.id)
    if not u:
        await update.message.reply_text("Use /start first.")
        return

    user_id = u[0]
    rows = _db.get_user_confessions(user_id)
    if not rows:
        await update.message.reply_text("No confessions yet.")
        return

    lines = ["Your confessions 🤫:"]
    for (confession_id, text, ts, is_approved, is_posted, likes, is_anon) in rows[:10]:
        lines.append(f"- {confession_id} ({ts}) likes={likes} approved={bool(is_approved)}")
        lines.append(f"  {_truncate(text, 120)}")
    await update.message.reply_text("\n".join(lines))


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message is None or update.effective_user is None:
        return

    text = (update.message.text or "").strip()

    # One-line chat: chat: #12 hello
    m_chat = re.match(r"^chat:\s*#(\d+)\s+(.+)$", text, flags=re.IGNORECASE | re.DOTALL)
    if m_chat:
        target_no = int(m_chat.group(1))
        msg = m_chat.group(2).strip()
        sender_public = _db.get_public_no(update.effective_user.id)
        target_user = _db.get_user_by_public_no(target_no)
        if not target_user:
            await update.message.reply_text("User not found ❌")
            return
        target_telegram_id = target_user[1]
        await context.bot.send_message(
            chat_id=int(target_telegram_id),
            text=f"💌 Message from #{sender_public}:\n{msg}",
        )
        await update.message.reply_text("Sent ✅")
        return

    # Set chat target without sending a message: chat: #12
    m_chat_set = re.match(r"^chat:\s*#(\d+)\s*$", text, flags=re.IGNORECASE)
    if m_chat_set:
        target_no = int(m_chat_set.group(1))
        target_user = _db.get_user_by_public_no(target_no)
        if not target_user:
            await update.message.reply_text("User not found ❌")
            return
        context.user_data[_CHAT_TARGET_PUBLIC_NO] = target_no
        await update.message.reply_text(f"Chat started with #{target_no} 💌\nSend your message now. Use /stopchat to stop.")
        return

    # Profile edits from /profile screen
    if text.lower().startswith("name:"):
        name = text[5:].strip()
        if name:
            _db.update_user_profile(update.effective_user.id, display_name=name)
            await update.message.reply_text("Display name updated.")
            return

    if text.lower().startswith("bio:"):
        bio = text[4:].strip()
        if bio:
            _db.update_user_profile(update.effective_user.id, bio=bio)
            await update.message.reply_text("Bio updated.")
            return

    action = context.user_data.get(_PENDING_ACTION)

    # Persistent chat mode: if a target is set and we're not in another multi-step action,
    # forward normal messages to the target.
    if action is None:
        target_no = context.user_data.get(_CHAT_TARGET_PUBLIC_NO)
        if isinstance(target_no, int):
            msg = text
            if msg:
                sender_public = _db.get_public_no(update.effective_user.id)
                target_user = _db.get_user_by_public_no(target_no)
                if not target_user:
                    context.user_data.pop(_CHAT_TARGET_PUBLIC_NO, None)
                    await update.message.reply_text("Chat target not found anymore ❌. Use /chat #<number> to start again.")
                    return
                target_telegram_id = target_user[1]
                await context.bot.send_message(
                    chat_id=int(target_telegram_id),
                    text=f"💌 Message from #{sender_public}:\n{msg}",
                )
                await update.message.reply_text("Sent ✅")
                return

    if action == "comment":
        context.user_data[_PENDING_ACTION] = None

        u = _db.get_user_by_telegram_id(update.effective_user.id)
        if not u:
            await update.message.reply_text("Use /start first.")
            return

        reply_to = None
        m = re.match(r"^replyto:\s*(CMT[0-9A-F]{8})\s+(.*)$", text, flags=re.IGNORECASE | re.DOTALL)
        if m:
            reply_to = m.group(1).upper()
            text = m.group(2).strip()

        text = _truncate(text, MAX_COMMENT_LENGTH)
        comment_id, _ = _db.add_comment(user_id=u[0], comment_text=text, reply_to=reply_to)

        await update.message.reply_text(f"✅ Comment received. ID: {comment_id}\n⏳ Waiting for admin approval.")

        if ADMIN_CHAT_ID is not None:
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("Approve", callback_data=f"approve_comment:{comment_id}"),
                        InlineKeyboardButton("Reject", callback_data=f"reject_comment:{comment_id}"),
                    ]
                ]
            )
            public_no = _db.get_public_no(update.effective_user.id)
            await context.bot.send_message(
                chat_id=int(ADMIN_CHAT_ID),
                text=f"🆕 New comment {comment_id}\nFrom: #{public_no}\n\n{text}",
                reply_markup=kb,
            )
        return

    if action == "confess":
        context.user_data[_PENDING_ACTION] = None

        u = _db.get_user_by_telegram_id(update.effective_user.id)
        if not u:
            await update.message.reply_text("Use /start first.")
            return

        text = _truncate(text, MAX_CONFESSION_LENGTH)
        confession_id, _ = _db.add_confession(user_id=u[0], confession_text=text, is_anonymous=True)

        conf_no = _db.get_confession_public_no(confession_id)
        conf_no_text = f"#{conf_no}" if conf_no is not None else confession_id
        await update.message.reply_text(f"✅ Confession received. ID: {conf_no_text}\n⏳ Waiting for admin approval.")

        if ADMIN_CHAT_ID is not None:
            kb = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("Approve", callback_data=f"approve_confession:{confession_id}"),
                        InlineKeyboardButton("Reject", callback_data=f"reject_confession:{confession_id}"),
                    ]
                ]
            )
            public_no = _db.get_public_no(update.effective_user.id)
            conf_no = _db.get_confession_public_no(confession_id)
            conf_no_text = f"#{conf_no}" if conf_no is not None else confession_id
            await context.bot.send_message(
                chat_id=int(ADMIN_CHAT_ID),
                text=f"🆕 New confession {conf_no_text}\nFrom: #{public_no} (anonymous to public)\n\n{text}",
                reply_markup=kb,
            )
        return

    if action == "confession_comment":
        context.user_data[_PENDING_ACTION] = None

        conf_id = context.user_data.get(_PENDING_CONFESSION_ID)
        context.user_data.pop(_PENDING_CONFESSION_ID, None)
        if not conf_id:
            await update.message.reply_text("Missing confession id ❌")
            return

        u = _db.get_user_by_telegram_id(update.effective_user.id)
        if not u:
            await update.message.reply_text("Use /start first.")
            return

        comment_text = _truncate(text, MAX_COMMENT_LENGTH)
        reply_id = _db.add_confession_comment(confession_id=conf_id, user_id=u[0], comment_text=comment_text)
        conf_no = _db.get_confession_public_no(conf_id)
        conf_no_text = f"#{conf_no}" if conf_no is not None else conf_id
        await update.message.reply_text(f"✅ Comment added to Confession {conf_no_text}. Reply ID: {reply_id}")
        return

    if action == "contact":
        context.user_data[_PENDING_ACTION] = None

        u = _db.get_user_by_telegram_id(update.effective_user.id)
        if not u:
            await update.message.reply_text("Use /start first.")
            return

        msg_id = _db.add_admin_message(user_id=u[0], message_text=_truncate(text, 2000))
        await update.message.reply_text(f"✅ Sent to admin. Ticket ID 🎫: {msg_id}")

        if ADMIN_CHAT_ID is not None:
            await context.bot.send_message(
                chat_id=int(ADMIN_CHAT_ID),
                text=f"🆘 New contact ticket #{msg_id}\nFrom: {u[4]}\n\n{text}\n\nReply with: /reply {msg_id} <your message>",
            )
        return

    # Default fallback
    await update.message.reply_text("Use /help to see commands.")


async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.callback_query is None:
        return

    q = update.callback_query
    await q.answer()

    data = q.data or ""

    # Public menus (any user)
    if data == "menu:home":
        await context.bot.send_message(chat_id=q.from_user.id, text="Main menu 🧭", reply_markup=_main_menu_keyboard())
        return
    if data == "menu:profile":
        await _send_profile(chat_id=q.from_user.id, telegram_id=q.from_user.id, context=context)
        return
    if data == "menu:confess":
        await _prompt_action(chat_id=q.from_user.id, context=context, action="confess")
        return
    if data == "menu:contact":
        await _prompt_action(chat_id=q.from_user.id, context=context, action="contact")
        return
    if data == "menu:rules":
        await context.bot.send_message(chat_id=q.from_user.id, text="Rules 📜:\n1) No hate / harassment.\n2) No doxxing.\n3) No illegal content.\n4) Admin may reject content.")
        return
    if data == "menu:about":
        await context.bot.send_message(chat_id=q.from_user.id, text="About ℹ️:\nThis bot supports confessions 🤫, comments 💬, and admin contact 🆘.")
        return
    if data == "menu:chat":
        await context.bot.send_message(
            chat_id=q.from_user.id,
            text=(
                "To chat with someone, send: `chat: #<number> your message`\n"
                "Example: `chat: #12 hi` 💌\n\n"
                "Or use /stopchat to stop."
            ),
        )
        return
    if data == "profile:edit_name":
        await context.bot.send_message(chat_id=q.from_user.id, text="Send: `name: Your Name` ✏️")
        return
    if data == "profile:edit_bio":
        await context.bot.send_message(chat_id=q.from_user.id, text="Send: `bio: your bio` 📝")
        return

    # Confession comment actions from channel posts
    if data.startswith("conf_comment:"):
        conf_id = data.split(":", 1)[1]
        context.user_data[_PENDING_CONFESSION_ID] = conf_id
        await _prompt_action(chat_id=q.from_user.id, context=context, action="confession_comment")
        return

    if data.startswith("conf_view_comments:"):
        conf_id = data.split(":", 1)[1]
        conf_no = _db.get_confession_public_no(conf_id)
        conf_no_text = f"#{conf_no}" if conf_no is not None else conf_id
        rows = _db.get_confession_comments(conf_id, limit=20)
        if not rows:
            await context.bot.send_message(chat_id=q.from_user.id, text=f"No comments yet for Confession {conf_no_text} 👀")
            return
        lines = [f"Comments for Confession {conf_no_text} 👀:"]
        for (cid, ctext, ts) in rows:
            lines.append(f"- {cid} ({ts})")
            lines.append(f"  {_truncate(ctext, 160)}")
        await context.bot.send_message(chat_id=q.from_user.id, text="\n".join(lines))
        return

    # Admin-only actions
    if q.from_user is None or not _is_admin(q.from_user.id):
        await q.edit_message_text("⛔ Admin only.")
        return
    if data.startswith("approve_comment:"):
        comment_id = data.split(":", 1)[1]
        await _approve_comment_by_id(context, comment_id, q)
        return

    if data.startswith("reject_comment:"):
        comment_id = data.split(":", 1)[1]
        _db.reject_comment(comment_id)
        await q.edit_message_text(f"❌ Rejected comment {comment_id}.")
        return

    if data.startswith("approve_confession:"):
        confession_id = data.split(":", 1)[1]
        await _approve_confession_by_id(context, confession_id, q)
        return

    if data.startswith("reject_confession:"):
        confession_id = data.split(":", 1)[1]
        _db.reject_confession(confession_id)
        await q.edit_message_text(f"❌ Rejected confession {confession_id}.")
        return


async def _approve_comment_by_id(context: ContextTypes.DEFAULT_TYPE, comment_id: str, q):
    row = _db.get_comment(comment_id)
    if not row:
        await q.edit_message_text(f"Comment {comment_id} not found.")
        return

    _db.approve_comment(comment_id)
    text = row[0]

    target_chat_id = COMMENT_CHANNEL_ID or ADMIN_CHAT_ID
    if target_chat_id is None:
        await q.edit_message_text(f"✅ Approved comment {comment_id}, but no COMMENT_CHANNEL_ID/ADMIN_CHAT_ID configured to post.")
        return

    await context.bot.send_message(chat_id=int(target_chat_id), text=f"Comment #{comment_id}\n\n{text}")
    _db.mark_as_posted(comment_id, "comment")
    await q.edit_message_text(f"✅ Approved and posted comment {comment_id}.")


async def _approve_confession_by_id(context: ContextTypes.DEFAULT_TYPE, confession_id: str, q):
    row = _db.get_confession(confession_id)
    if not row:
        await q.edit_message_text(f"Confession {confession_id} not found.")
        return

    _db.approve_confession(confession_id)
    text = row[0]

    target_chat_id = CONFESS_CHANNEL_ID or ADMIN_CHAT_ID
    if target_chat_id is None:
        await q.edit_message_text(f"✅ Approved confession {confession_id}, but no CONFESS_CHANNEL_ID/ADMIN_CHAT_ID configured to post.")
        return

    buttons = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("💬 Comment", url=f"{BOT_LINK}?start=c_{confession_id}"),
                InlineKeyboardButton("👀 View comments", url=f"{BOT_LINK}?start=v_{confession_id}"),
            ]
        ]
    )
    conf_no = _db.get_confession_public_no(confession_id)
    conf_no_text = f"#{conf_no}" if conf_no is not None else confession_id
    await context.bot.send_message(
        chat_id=int(target_chat_id),
        text=f"Confession {conf_no_text}\n\n{text}",
        reply_markup=buttons,
    )
    _db.mark_as_posted(confession_id, "confession")
    await q.edit_message_text(f"✅ Approved and posted confession {conf_no_text}.")
