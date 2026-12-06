import os
import threading
from flask import Flask
import telebot
from telebot import types
from tradingview_ta import TA_Handler, Interval

# Put your Telegram Bot Token inside the quotes
API_TOKEN = '9077092781:AAEsUaehtVmawbqX4_hbp1Fc5uiYOOnzJtg'
bot = telebot.TeleBot(API_TOKEN)

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running 24/7!"

def run_web():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

ASSETS = {
    "EUR/JPY": "EURJPY", "EUR/CAD": "EURCAD", "AUD/CAD": "AUDCAD",
    "AUD/CHF": "AUDCHF", "AUD/USD": "AUDUSD", "CAD/CHF": "CADCHF",
    "CAD/JPY": "CADJPY", "CHF/JPY": "CHFJPY", "EUR/CHF": "EURCHF",
    "EUR/GBP": "EURGBP", "EUR/USD": "EURUSD", "GBP/AUD": "GBPAUD",
    "GBP/CAD": "GBPCAD", "GBP/CHF": "GBPCHF", "GBP/USD": "GBPUSD",
    "USD/CAD": "USDCAD", "USD/CHF": "USDCHF", "USD/JPY": "USDJPY",
    "GBP/JPY": "GBPJPY", "AUD/JPY": "AUDJPY", "EUR/AUD": "EURAUD"
}

user_data = {}

@bot.message_handler(commands=['start'])
def send_welcome(message):
    markup = types.InlineKeyboardMarkup(row_width=3)
    buttons = [types.InlineKeyboardButton(text=name, callback_data=f"asset_{name}") for name in ASSETS.keys()]
    markup.add(*buttons)
    bot.send_message(message.chat.id, "Select a currency pair:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("asset_"))
def select_time(call):
    asset_name = call.data.split("_")[1]
    user_data[call.message.chat.id] = asset_name
    
    markup = types.InlineKeyboardMarkup(row_width=3)
    times = ["1", "2", "5", "10", "15", "30"]
    buttons = [types.InlineKeyboardButton(f"{t} min", callback_data=f"time_{t}") for t in times]
    markup.add(*buttons)
    
    bot.edit_message_text(
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        text=f"Asset: **{asset_name}**\nSelect expiration time:",
        parse_mode="Markdown",
        reply_markup=markup
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("time_"))
def analyze_market(call):
    chat_id = call.message.chat.id
    trade_time = call.data.split("_")[1]
    asset_name = user_data.get(chat_id, "EUR/USD")
    symbol = ASSETS[asset_name]
    
    bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text="⏳ Analyzing market data...")
    
    if trade_time in ["1", "2"]:
        tf = Interval.INTERVAL_1_MINUTE
    elif trade_time in ["5", "10"]:
        tf = Interval.INTERVAL_5_MINUTES
    else:
        tf = Interval.INTERVAL_15_MINUTES
    
    analysis = None
    source_used = "FXCM"
    
    # Try FXCM first, fallback to FX_IDC if unavailable
    for exchange_name in ["FXCM", "FX_IDC"]:
        try:
            handler = TA_Handler(
                symbol=symbol,
                screener="forex",
                exchange=exchange_name,
                interval=tf
            )
            analysis = handler.get_analysis()
            source_used = exchange_name
            break
        except Exception:
            continue
            
    if analysis is None:
        bot.edit_message_text(
            chat_id=chat_id,
            message_id=call.message.message_id,
            text="⚠️ Market is currently closed (Weekend) or data is unavailable. Try again on Monday."
        )
        return

    rec = analysis.summary['RECOMMENDATION']
    buy_count = analysis.summary['BUY']
    sell_count = analysis.summary['SELL']
    
    if rec in ["BUY", "STRONG_BUY"]:
        signal = "🟢 UP (CALL)"
    elif rec in ["SELL", "STRONG_SELL"]:
        signal = "🔴 DOWN (PUT)"
    else:
        signal = "⚪ NEUTRAL (Wait, no clear signal)"

    result_text = (
        f"📊 **Market Analysis ({source_used}):**\n\n"
        f"🔹 **Asset:** {asset_name}\n"
        f"⏱ **Expiration:** {trade_time} min\n"
        f"📈 **Signal:** {signal}\n\n"
        f"📋 *Indicators Summary:*\n"
        f"Buy: {buy_count} | Sell: {sell_count}"
    )
    
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton("🔄 New Analysis", callback_data="restart"))
    
    bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text=result_text, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data == "restart")
def restart(call):
    send_welcome(call.message)

if __name__ == "__main__":
    threading.Thread(target=run_web).start()
    bot.polling(none_stop=True)

