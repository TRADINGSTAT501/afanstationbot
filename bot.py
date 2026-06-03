import logging
import os
import pickle
import asyncio
import re
from datetime import datetime
import numpy as np
import pandas as pd
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.error import Forbidden, TelegramError

# Enable clean logging
logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)

TOKEN = "8584361043:AAHUxT06CzODuLb3az5hwpOCZeQU0bqhmCo"

# 👑 YOUR VERIFIED ADMIN ID
ADMIN_ID = 1733542644  

DB_FILE = "academy_users.pkl"

# Initialize or Load Database safely
if os.path.exists(DB_FILE):
    try:
        with open(DB_FILE, "rb") as f:
            USER_DATABASE = pickle.load(f)
    except Exception:
        USER_DATABASE = {}
else:
    USER_DATABASE = {}

def save_database():
    try:
        with open(DB_FILE, "wb") as f:
            pickle.dump(USER_DATABASE, f)
    except Exception as e:
        logging.error(f"Failed to save database: {e}")

def escape_markdown(text):
    """Escapes special characters to prevent Markdown parsing crashes."""
    if not text:
        return ""
    return re.sub(r'([_*\[\]()~`>#+\-=|{}.!])', r'\\\1', str(text))

# =====================================================================
# ALGORITHMIC PATTERN MATCHING & STATS ENGINE
# =====================================================================
class TradingAcademyEngine:
    @staticmethod
    def detect_marubozu(open_p, high_p, low_p, close_p, threshold_pct=0.85) -> bool:
        body = abs(close_p - open_p)
        total_range = high_p - low_p
        if total_range == 0: 
            return False
        return (body / total_range) >= threshold_pct

    @staticmethod
    def detect_hammer(open_p, high_p, low_p, close_p, body_threshold=0.3, lower_wick_threshold=0.6) -> bool:
        total_range = high_p - low_p
        if total_range == 0: 
            return False
        body = abs(close_p - open_p)
        lower_wick = min(open_p, close_p) - low_p
        return (lower_wick / total_range >= lower_wick_threshold) and (body / total_range <= body_threshold)

# =====================================================================
# INTERACTIVE KEYBOARD PANEL GENERATORS
# =====================================================================
def get_main_menu_keyboard():
    keyboard = [
        [InlineKeyboardButton("🟩 🕯️ Candlestick Patterns 🟩", callback_data="menu_candles")],
        [InlineKeyboardButton("🟩 📉 Price Action Core   🟩", callback_data="menu_pa")],
        [InlineKeyboardButton("🟩 🏛️ Smart Money Concepts🟩", callback_data="menu_smc")],
        [InlineKeyboardButton("🟩 📊 Technical Indicators🟩", callback_data="menu_indicators")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_back_button(parent_menu_data):
    return InlineKeyboardMarkup([[InlineKeyboardButton("🟢 🔙 Return Back 🟢", callback_data=parent_menu_data)]])

def get_admin_date_keyboard_v2():
    keyboard = []
    row = []
    current_year_month = datetime.now().strftime("%Y-%m")

    for day in range(1, 32):
        day_str = f"{day:02d}"
        target_date_string = f"{current_year_month}-{day_str}"
        
        has_joins = any(u.get("join_date") == target_date_string for u in USER_DATABASE.values())
        has_stops = any(u.get("stop_date") == target_date_string for u in USER_DATABASE.values())
        
        if has_joins and has_stops:
            btn_label = f"{day_str}✨"  
        elif has_joins:
            btn_label = f"{day_str}📥"  
        elif has_stops:
            btn_label = f"{day_str}📤"  
        else:
            btn_label = day_str        

        row.append(InlineKeyboardButton(btn_label, callback_data=f"admin_check_day_{day_str}"))
        
        if len(row) == 7:
            keyboard.append(row)
            row = []
    if row:
        keyboard.append(row)
        
    return InlineKeyboardMarkup(keyboard)

# =====================================================================
# COMMAND HANDLERS WITH CORE USER TELEMETRY
# =====================================================================
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    chat_id = update.effective_chat.id
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    if chat_id not in USER_DATABASE:
        USER_DATABASE[chat_id] = {
            "username": f"@{user.username}" if user.username else user.first_name,
            "tier": "Premium" if chat_id == ADMIN_ID else "Free Learner",
            "is_active": True,
            "join_date": current_date,
            "stop_date": None
        }
    else:
        USER_DATABASE[chat_id]["is_active"] = True  
        USER_DATABASE[chat_id]["stop_date"] = None 
        if "join_date" not in USER_DATABASE[chat_id]:
            USER_DATABASE[chat_id]["join_date"] = current_date
        
    save_database()
        
    welcome_text = (
        f"📈 *Welcome to the Trading Academy Bot, {user.first_name}!* 📉\n\n"
        "Your interactive gateway to mastering the financial markets.\n"
        "Select a learning pathway from the green dashboard below to instantly spawn a lesson card:"
    )
    await update.message.reply_text(welcome_text, parse_mode="Markdown", reply_markup=get_main_menu_keyboard())

async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("⛔ *Unauthorized Access:* Console locked.", parse_mode="Markdown")
        return

    checking_msg = await update.message.reply_text("🔄 *Pinging database profiles to calculate active metrics...*", parse_mode="Markdown")

    all_chat_ids = list(USER_DATABASE.keys())
    current_date = datetime.now().strftime("%Y-%m-%d")
    
    for cid in all_chat_ids:
        try:
            await context.bot.send_chat_action(chat_id=cid, action="typing")
            USER_DATABASE[cid]["is_active"] = True
            USER_DATABASE[cid]["stop_date"] = None
            if "join_date" not in USER_DATABASE[cid]:
                USER_DATABASE[cid]["join_date"] = current_date
        except Forbidden:
            if USER_DATABASE[cid].get("is_active", True) is True or USER_DATABASE[cid].get("stop_date") is None:
                USER_DATABASE[cid]["stop_date"] = current_date
            USER_DATABASE[cid]["is_active"] = False
        except TelegramError:
            pass
        await asyncio.sleep(0.01)

    save_database()

    total_joined = len(USER_DATABASE)
    active_users = sum(1 for u in USER_DATABASE.values() if u.get("is_active", True))
    stopped_users = total_joined - active_users
    tier_free = sum(1 for u in USER_DATABASE.values() if u.get("tier") != "Premium")
    tier_premium = total_joined - tier_free

    current_month_year = datetime.now().strftime("%B %Y")

    admin_report = (
        "📊 *SYSTEM COMMAND CONSOLE (LIVE STATS)*\n"
        "-------------------------------------\n"
        f"👥 *Total Users Joined:* `{total_joined}`\n"
        f"🟢 *Active Users:* `{active_users}`\n"
        f"🔴 *Stopped Bot:* `{stopped_users}`\n\n"
        "🏷️ *SUBSCRIBER BREAKDOWN:*\n"
        f"• 🆓 *Free Tier Learners:* `{tier_free}`\n"
        f"• 💎 *Premium Access Tier:* `{tier_premium}`\n\n"
        f"📅 *FILTER BY DATE ({current_month_year}):*\n"
        "Select a day number below to audit daily actions:"
    )
    
    try:
        await checking_msg.delete()
    except Exception:
        pass
        
    await update.message.reply_text(admin_report, parse_mode="Markdown", reply_markup=get_admin_date_keyboard_v2())

# =====================================================================
# INTERACTIVE CALL ROUTING & CONTENT DELIVERY ENGINE
# =====================================================================
async def menu_navigation_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat_id
    data = query.data

    # Calendar Audit Action Reports Engine
    if data.startswith("admin_check_day_"):
        if chat_id != ADMIN_ID:
            return 
            
        target_day = data.split("_")[-1]
        current_year_month = datetime.now().strftime("%Y-%m") 
        target_date_string = f"{current_year_month}-{target_day}" 

        joined_list = []
        stopped_list = []

        for uid, udata in USER_DATABASE.items():
            safe_username = escape_markdown(udata.get("username", f"ID: {uid}"))
            if udata.get("join_date") == target_date_string:
                joined_list.append(safe_username)
            if udata.get("stop_date") == target_date_string:
                stopped_list.append(safe_username)

        joined_text = "\n".join([f"• {u}" for u in joined_list[:15]]) if joined_list else "• No registrations."
        stopped_text = "\n".join([f"• {u}" for u in stopped_list[:15]]) if stopped_list else "• No users stopped."

        audit_message = (
            f"📅 *Audit Report For Date:* `{target_date_string}`\n"
            "-------------------------------------\n"
            f"📥 *New Registrations:* `{len(joined_list)}` users\n"
            f"{joined_text}\n\n"
            f"📤 *Stopped Bot Metrics:* `{len(stopped_list)}` users\n"
            f"{stopped_text}"
        )
        await query.message.reply_text(audit_message, parse_mode="Markdown")
        return

    # NAVIGATION ROUTING STREAM
    if data == "main_menu":
        await context.bot.send_message(chat_id=chat_id, text="📈 *Main Academy Matrix:*", parse_mode="Markdown", reply_markup=get_main_menu_keyboard())
    
    elif data == "menu_candles":
        keyboard = [
            [InlineKeyboardButton("✅ 🟩 Marubozu Momentum", callback_data="content_marubozu")],
            [InlineKeyboardButton("✅ 🔨 Hammer Reversals", callback_data="content_hammer")],
            [InlineKeyboardButton("🟢 🔙 Back to Main Menu", callback_data="main_menu")]
        ]
        await context.bot.send_message(chat_id=chat_id, text="🕯️ *Candlestick Patterns Mastery*", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif data == "menu_pa":
        keyboard = [
            [InlineKeyboardButton("✅ 📐 Support & Resistance", callback_data="content_sr")],
            [InlineKeyboardButton("🟢 🔙 Back to Main Menu", callback_data="main_menu")]
        ]
        await context.bot.send_message(chat_id=chat_id, text="📉 *Price Action Blueprint*", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif data == "menu_smc":
        keyboard = [
            [InlineKeyboardButton("✅ ⚔️ Structure Rules", callback_data="content_structure")],
            [InlineKeyboardButton("🟢 🔙 Back to Main Menu", callback_data="main_menu")]
        ]
        await context.bot.send_message(chat_id=chat_id, text="🏛️ *Smart Money Concepts*", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))
        
    elif data == "menu_indicators":
        keyboard = [
            [InlineKeyboardButton("✅ 📈 RSI Divergence Rules", callback_data="content_rsi")],
            [InlineKeyboardButton("🟢 🔙 Back to Main Menu", callback_data="main_menu")]
        ]
        await context.bot.send_message(chat_id=chat_id, text="📊 *Technical Indicators*", parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(keyboard))

    # SAFE TEXT-BASED METHOD CARDS (NO PHOTOS = NO 400 BAD REQUEST CRASHES)
    elif data == "content_marubozu":
        text = "🟩 *MARUBOZU ANATOMY*\n\nSolid body, zero shadows. Strong buying momentum. Indicates aggressive, unmitigated institutional order accumulation."
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", reply_markup=get_back_button("menu_candles"))
        
    elif data == "content_hammer":
        text = "🔨 *THE HAMMER REVERSAL*\n\nFeatures a long lower shadow wick structural trend shift. Signals massive demand injection picking up liquidity lows."
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", reply_markup=get_back_button("menu_candles"))
        
    elif data == "content_sr":
        text = "📐 *SUPPORT & RESISTANCE*\n\nHorizontal demand floors and supply ceilings where structural price rejections routinely cluster."
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", reply_markup=get_back_button("menu_pa"))
        
    elif data == "content_structure":
        text = "⚔️ *MARKET STRUCTURE*\n\nBOS indicates trend continuation. CHoCH marks structural shift, defining when old trend dynamics change character."
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", reply_markup=get_back_button("menu_smc"))
        
    elif data == "content_rsi":
        text = "📈 *RSI MOMENTUM DIVERGENCES*\n\nExposing volume exhaustion signals cleanly by mapping divergences between price actions and trend indicator waves."
        await context.bot.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", reply_markup=get_back_button("menu_indicators"))

# =====================================================================
# SYSTEM APPLICATION BOOTSTRAPPER
# =====================================================================
def main():
    app = Application.builder().token(TOKEN).build()
    
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("admin", admin_command))  
    app.add_handler(CallbackQueryHandler(menu_navigation_handler))
    
    print("Bot engine is running smoothly... Listening for Telegram signals.")
    app.run_polling(poll_interval=1.0, allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()