import asyncio
import json
import os
import random
from pathlib import Path

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = "9276976902:AAF6jya8UsVG_73dN9WkaYpRxYrdEUH9Q4c"  # Set a new token locally; do not commit it.
TOKEN = os.getenv("BOT_TOKEN") or BOT_TOKEN
if not TOKEN:
    raise RuntimeError("Set BOT_TOKEN in bot.py before starting the bot.")

# Comma-separated Telegram user IDs allowed to use the bot, e.g. "12345,67890".
# Leave empty or unset to allow everyone.
ALLOWED_USER_IDS = {
    int(x) for x in os.getenv("ALLOWED_USER_IDS", "").replace(" ", "").split(",") if x
}

DATA_DIR = Path(__file__).parent / "data"

with open(DATA_DIR / "2015.json", encoding="utf-8") as f:
    DATA_2015 = json.load(f)["questions"]
with open(DATA_DIR / "2017.json", encoding="utf-8") as f:
    DATA_2017 = json.load(f)["questions"]
with open(DATA_DIR / "2016.json", encoding="utf-8") as f:
    DATA_2016 = json.load(f)["questions"]

DATA = {"2015": DATA_2015, "2017": DATA_2017, "2016": DATA_2016}

# per-user quiz state
state = {}


def main_menu():
    kb = [
        [InlineKeyboardButton("2015", callback_data="year:2015")],
        [InlineKeyboardButton("2016", callback_data="year:2016")],
        [InlineKeyboardButton("2017", callback_data="year:2017")],
    ]
    return InlineKeyboardMarkup(kb)


def count_menu():
    kb = [
        [
            InlineKeyboardButton("10", callback_data="count:10"),
            InlineKeyboardButton("30", callback_data="count:30"),
        ],
        [
            InlineKeyboardButton("50", callback_data="count:50"),
            InlineKeyboardButton("All", callback_data="count:100"),
        ],
        [InlineKeyboardButton("« Back", callback_data="back")],
    ]
    return InlineKeyboardMarkup(kb)


def answer_menu(q):
    kb = []
    for opt in q["options"]:
        letter = opt[0]  # "A", "B", ...
        kb.append([InlineKeyboardButton(opt, callback_data=f"ans:{letter}")])
    return InlineKeyboardMarkup(kb)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📘 IT Exit Exam Practice Bot\n\nChoose a year:",
        reply_markup=main_menu(),
    )


async def on_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if ALLOWED_USER_IDS and query.from_user.id not in ALLOWED_USER_IDS:
        await query.answer("⛔ Not authorized", show_alert=True)
        return
    await query.answer()
    data = query.data
    uid = query.from_user.id

    if data.startswith("year:"):
        year = data.split(":")[1]
        state[uid] = {"year": year}
        await query.edit_message_text(
            f"Year {year} selected.\n\nHow many questions do you want to practice?",
            reply_markup=count_menu(),
        )
        return

    if data == "back":
        state.pop(uid, None)
        await query.edit_message_text("Choose a year:", reply_markup=main_menu())
        return

    if data.startswith("count:"):
        n = int(data.split(":")[1])
        year = state.get(uid, {}).get("year", "2015")
        qs = DATA[year][:]
        random.shuffle(qs)
        n = min(n, len(qs))
        qs = qs[:n]
        state[uid] = {"year": year, "questions": qs, "index": 0, "score": 0}
        await send_question(query, uid)
        return

    if data.startswith("ans:"):
        letter = data.split(":")[1]
        s = state.get(uid)
        if not s or "questions" not in s:
            return
        q = s["questions"][s["index"]]
        correct = letter == q["answer"]
        if correct:
            s["score"] += 1
            feedback = f"✅ Correct!\n\n{letter}. {q['options'][ord(letter) - 65][3:]}"
        else:
            correct_opt = q["options"][ord(q["answer"]) - 65]
            feedback = (
                f"❌ Wrong.\n\nCorrect answer: {q['answer']} — {correct_opt[3:]}\n\n"
                f"💡 {q.get('explanation', 'No explanation.')}"
            )
        await query.edit_message_text(feedback)
        s["index"] += 1
        if s["index"] >= len(s["questions"]):
            total = len(s["questions"])
            score = s["score"]
            kb = [[InlineKeyboardButton("🔁 Restart", callback_data="back")]]
            await query.message.reply_text(
                f"🏁 Quiz complete!\n\nScore: {score}/{total} ({round(score / total * 100)}%)",
                reply_markup=InlineKeyboardMarkup(kb),
            )
            del state[uid]
        else:
            await send_question(query, uid)


async def send_question(query, uid):
    s = state[uid]
    q = s["questions"][s["index"]]
    header = f"Question {s['index'] + 1}/{len(s['questions'])}\n\n"
    await query.message.reply_text(
        header + q["question"],
        reply_markup=answer_menu(q),
    )


def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start, filters=filters.User(user_id=list(ALLOWED_USER_IDS)) if ALLOWED_USER_IDS else None))
    app.add_handler(CallbackQueryHandler(on_callback))
    print("Bot running…")
    asyncio.set_event_loop(asyncio.new_event_loop())
    app.run_polling()


if __name__ == "__main__":
    main()