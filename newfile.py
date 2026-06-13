import sqlite3
import telebot
from telebot import types
import sys

TOKEN = '8880570339:AAEzm7lp7rTRh378DO9deC_uxJLP9XkgasA'
ADMIN_CHAT_ID = -1004448669851  

print("[1/3] Запуск скрипта...")

# Инициализация базы данных
try:
    conn = sqlite3.connect('clicker_base.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            score INTEGER DEFAULT 0,
            click_power INTEGER DEFAULT 1
        )
    ''')
    conn.commit()
    conn.close()
    print("[2/3] База данных успешно подключена!")
except Exception as e:
    print(f"[ОШИБКА БД]: {e}")
    sys.exit()

# Подключение к Telegram
try:
    bot = telebot.TeleBot(TOKEN, threaded=False) # threaded=False помогает избежать зависаний на телефонах
    print("[3/3] Соединение с Telegram настроено!")
except Exception as e:
    print(f"[ОШИБКА ТОКЕНА]: {e}")
    sys.exit()

# --- ФУНКЦИИ БД ---
def get_user_data(user_id):
    conn = sqlite3.connect('clicker_base.db')
    cursor = conn.cursor()
    cursor.execute('SELECT score, click_power FROM users WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    if row is None:
        cursor.execute('INSERT INTO users (user_id, score, click_power) VALUES (?, 0, 1)', (user_id,))
        conn.commit()
        score, click_power = 0, 1
    else:
        score, click_power = row[0], row[1]
    conn.close()
    return score, click_power

def update_score(user_id, new_score):
    conn = sqlite3.connect('clicker_base.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET score = ? WHERE user_id = ?', (new_score, user_id))
    conn.commit()
    conn.close()

def upgrade_click(user_id, new_score, new_power):
    conn = sqlite3.connect('clicker_base.db')
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET score = ?, click_power = ? WHERE user_id = ?', (new_score, new_power, user_id))
    conn.commit()
    conn.close()

# --- ИНТЕРФЕЙС И КЛИКЕР ---
def get_game_keyboard(score):
    markup = types.InlineKeyboardMarkup()
    btn_click = types.InlineKeyboardButton(text=f"🔘 КЛИК! ({score})", callback_data="click")
    btn_shop = types.InlineKeyboardButton(text="🛍 Магазин", callback_data="open_shop")
    markup.add(btn_click)
    markup.add(btn_shop)
    return markup

@bot.message_handler(commands=['start', 'game'])
def start_game(message):
    print(f"Получена команда /start от пользователя {message.from_user.id}")
    user_id = message.from_user.id
    score, click_power = get_user_data(user_id)
    bot.send_message(
        message.chat.id, 
        f"Привет! Ты в игре.\nСила клика: +{click_power}", 
        reply_markup=get_game_keyboard(score)
    )

@bot.callback_query_handler(func=lambda call: call.data in ["click", "open_shop", "back_to_game"] or call.data.startswith("buy_"))
def callback_worker(call):
    user_id = call.from_user.id
    score, click_power = get_user_data(user_id)
    
    if call.data == "click":
        new_score = score + click_power
        update_score(user_id, new_score)
        try:
            bot.edit_message_reply_markup(chat_id=call.message.chat.id, message_id=call.message.message_id, reply_markup=get_game_keyboard(new_score))
        except Exception:
            pass
        bot.answer_callback_query(call.id, text=f"+{click_power}!")
        
    elif call.data == "open_shop":
        next_level_cost = click_power * 50 
        markup = types.InlineKeyboardMarkup()
        btn_buy = types.InlineKeyboardButton(text=f"🔥 Купить за {next_level_cost}", callback_data="buy_multiclick")
        btn_back = types.InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_game")
        markup.add(btn_buy, btn_back)
        
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=f"🛒 Магазин\nБаланс: {score}\nКлик: +{click_power}", reply_markup=markup)
        bot.answer_callback_query(call.id)
        
    elif call.data == "buy_multiclick":
        cost = click_power * 50
        if score >= cost:
            new_score = score - cost
            new_power = click_power + 1
            upgrade_click(user_id, new_score, new_power)
            bot.answer_callback_query(call.id, text="Успешно куплено!")
            callback_worker(types.CallbackQuery(id=call.id, from_user=call.from_user, chat_instance=call.chat_instance, json_string="", data="open_shop", message=call.message))
        else:
            bot.answer_callback_query(call.id, text="Недостаточно очков!", show_alert=True)
            
    elif call.data == "back_to_game":
        bot.edit_message_text(chat_id=call.message.chat.id, message_id=call.message.message_id, text=f"Играй! Сила клика: +{click_power}", reply_markup=get_game_keyboard(score))
        bot.answer_callback_query(call.id)

# --- РАБОЧИЙ ЧАТ ---
@bot.message_handler(func=lambda message: message.chat.type == 'private')
def forward_to_chat(message):
    print(f"Новое сообщение от {message.from_user.id} пересылается в чат...")
    info_text = f"📩 #Сообщение\nОт: {message.from_user.first_name}\nID: {message.from_user.id}\n\nТекст: {message.text}"
    bot.send_message(ADMIN_CHAT_ID, info_text)
    bot.reply_to(message, "Отправлено в рабочий чат!")

@bot.message_handler(func=lambda message: message.chat.id == ADMIN_CHAT_ID)
def reply_to_user(message):
    if message.reply_to_message and "#Сообщение" in message.reply_to_message.text:
        try:
            lines = message.reply_to_message.text.split('\n')
            user_id = None
            for line in lines:
                if line.startswith("ID: "):
                    user_id = int(line.replace("ID: ", "").strip())
                    break
            if user_id:
                bot.send_message(user_id, f"💬 Ответ от админа:\n\n{message.text}")
                bot.reply_to(message, "✅ Доставлено!")
        except Exception as e:
            bot.reply_to(message, f"❌ Ошибка: {e}")

print("🤖 БОТ ЗАПУЩЕН И СЛУШАЕТ КОМАНДЫ...")
bot.infinity_polling()
