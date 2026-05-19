import logging
import sqlite3
import uuid
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Конфигурация
TOKEN = '8890952667:AAEHcvB7qnPkhVXfNKlBFInN5WqrcBmXo5U'
ADMIN_IDS = [1554051346, 6103456806]
DB_NAME = 'moderator_bot.db'

# Инициализация базы данных
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    
    # Таблица анкет
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,
            user_id INTEGER,
            username TEXT,
            age TEXT,
            description TEXT,
            status TEXT DEFAULT 'pending',
            admin_comment TEXT,
            created_at TIMESTAMP,
            updated_at TIMESTAMP
        )
    ''')
    
    # Таблица черного списка
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS blacklist (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            blocked_at TIMESTAMP,
            blocked_by INTEGER
        )
    ''')
    
    # Таблица шаблона анкеты
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS anketa_template (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            template_text TEXT
        )
    ''')
    
    # Таблица настроек
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    ''')
    
    # Вставляем дефолтный шаблон если его нет
    cursor.execute('SELECT COUNT(*) FROM anketa_template')
    if cursor.fetchone()[0] == 0:
        default_template = """📝 **Анкета кандидата в модераторы Aot:R**

1. Ваш игровой никнейм:
2. Ваш возраст:
3. Опыт модерации (если есть):
4. Почему вы хотите стать модератором?
5. Ваши сильные стороны:
6. Сколько времени готовы уделять модерации?"""
        cursor.execute('INSERT INTO anketa_template (id, template_text) VALUES (1, ?)', (default_template,))
    
    # Устанавливаем набор открытым по умолчанию
    cursor.execute('INSERT OR IGNORE INTO settings (key, value) VALUES ("recruitment_open", "true")')
    
    conn.commit()
    conn.close()

# Функции для работы с настройками
def is_recruitment_open():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT value FROM settings WHERE key = "recruitment_open"')
    result = cursor.fetchone()
    conn.close()
    return result and result[0] == "true"

def set_recruitment_status(status):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE settings SET value = ? WHERE key = "recruitment_open"', (str(status).lower(),))
    conn.commit()
    conn.close()

# Функции для работы с базой данных
def get_user_application(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? AND status != "deleted"', (user_id,))
    app = cursor.fetchone()
    conn.close()
    return app

def create_application(user_id, username, age, description):
    app_id = str(uuid.uuid4())[:8]
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT INTO applications (id, user_id, username, age, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
        (app_id, user_id, username, age, description, datetime.now(), datetime.now())
    )
    conn.commit()
    conn.close()
    return app_id

def update_application(user_id, age, description):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'UPDATE applications SET age = ?, description = ?, updated_at = ? WHERE user_id = ? AND status = "pending"',
        (age, description, datetime.now(), user_id)
    )
    conn.commit()
    conn.close()

def delete_application(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE applications SET status = "deleted" WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def get_all_applications():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE status = "pending" ORDER BY created_at DESC')
    apps = cursor.fetchall()
    conn.close()
    return apps

def get_user_applications(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? AND status != "deleted" ORDER BY created_at DESC', (user_id,))
    apps = cursor.fetchall()
    conn.close()
    return apps

def get_application_by_id(app_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE id = ?', (app_id,))
    app = cursor.fetchone()
    conn.close()
    return app

def update_application_status(app_id, status, admin_comment=None):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    if admin_comment:
        cursor.execute(
            'UPDATE applications SET status = ?, admin_comment = ?, updated_at = ? WHERE id = ?',
            (status, admin_comment, datetime.now(), app_id)
        )
    else:
        cursor.execute(
            'UPDATE applications SET status = ?, updated_at = ? WHERE id = ?',
            (status, datetime.now(), app_id)
        )
    conn.commit()
    conn.close()

def add_to_blacklist(user_id, username, blocked_by):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute(
        'INSERT OR REPLACE INTO blacklist (user_id, username, blocked_at, blocked_by) VALUES (?, ?, ?, ?)',
        (user_id, username, datetime.now(), blocked_by)
    )
    conn.commit()
    conn.close()

def remove_from_blacklist(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('DELETE FROM blacklist WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def is_blacklisted(user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM blacklist WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()
    conn.close()
    return result is not None

def get_blacklist():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM blacklist ORDER BY blocked_at DESC')
    users = cursor.fetchall()
    conn.close()
    return users

def get_anketa_template():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT template_text FROM anketa_template WHERE id = 1')
    template = cursor.fetchone()
    conn.close()
    return template[0] if template else ""

def update_anketa_template(new_template):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('UPDATE anketa_template SET template_text = ? WHERE id = 1', (new_template,))
    conn.commit()
    conn.close()

# Функция для массовой рассылки
async def notify_all_users(context, message):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT DISTINCT user_id FROM applications WHERE status != "deleted"')
    users = cursor.fetchall()
    conn.close()
    
    sent_count = 0
    for user in users:
        try:
            await context.bot.send_message(user[0], message)
            sent_count += 1
        except:
            pass
    return sent_count

# Клавиатуры
def get_main_keyboard():
    keyboard = [
        [InlineKeyboardButton("📝 Моя анкета", callback_data='my_anketa')],
        [InlineKeyboardButton("📋 Мои заявки", callback_data='my_applications')],
        [InlineKeyboardButton("📊 Итоги теста", callback_data='test_results')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_admin_keyboard():
    recruitment_status = "🔴 Закрыть набор" if is_recruitment_open() else "🟢 Открыть набор"
    keyboard = [
        [InlineKeyboardButton("📋 Заявки", callback_data='admin_applications')],
        [InlineKeyboardButton("🔍 Поиск кандидата по ID", callback_data='search_candidate')],
        [InlineKeyboardButton("🚫 Чёрный список", callback_data='blacklist_menu')],
        [InlineKeyboardButton("✏️ Редактировать анкетирование", callback_data='edit_template')],
        [InlineKeyboardButton(recruitment_status, callback_data='toggle_recruitment')]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_anketa_management_keyboard(has_anketa):
    keyboard = []
    if has_anketa:
        keyboard.append([InlineKeyboardButton("✏️ Редактировать анкету", callback_data='edit_anketa')])
        keyboard.append([InlineKeyboardButton("🗑️ Удалить анкету", callback_data='delete_anketa')])
        keyboard.append([InlineKeyboardButton("📤 Отправить администраторам", callback_data='send_to_admins')])
    else:
        keyboard.append([InlineKeyboardButton("📝 Создать анкету", callback_data='create_anketa')])
    keyboard.append([InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')])
    return InlineKeyboardMarkup(keyboard)

# Обработчики команд
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if is_blacklisted(user_id):
        await update.message.reply_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    if user_id in ADMIN_IDS:
        recruitment_status = "открыт ✅" if is_recruitment_open() else "закрыт ❌"
        await update.message.reply_text(
            f"👑 Панель администратора\n\n"
            f"Приветствую в программе по набору модеров в чат Aot:R\n"
            f"Статус набора: {recruitment_status}",
            reply_markup=get_admin_keyboard()
        )
    else:
        if not is_recruitment_open():
            await update.message.reply_text(
                "Приветствую в программе по набору модеров в чат Aot:R\n\n"
                "⚠️ Набор модераторов временно закрыт. Пожалуйста, ожидайте открытия набора.",
                reply_markup=get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                "Приветствую в программе по набору модеров в чат Aot:R, "
                "вы должны будете заполнить вашу анкету.",
                reply_markup=get_main_keyboard()
            )

async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if is_blacklisted(user_id) and user_id not in ADMIN_IDS:
        await query.edit_message_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    data = query.data
    
    # Обработка кнопок пользователя
    if data == 'my_anketa':
        await show_my_anketa(query, user_id)
    elif data == 'my_applications':
        await show_my_applications(query, user_id)
    elif data == 'test_results':
        await show_test_results(query, user_id)
    elif data == 'create_anketa':
        await start_create_anketa(query, user_id, context)
    elif data == 'edit_anketa':
        await start_edit_anketa(query, user_id, context)
    elif data == 'delete_anketa':
        await delete_user_anketa(query, user_id)
    elif data == 'send_to_admins':
        await send_to_admins(query, user_id, context)
    elif data == 'back_to_main':
        await back_to_main(query, user_id)
    
    # Обработка кнопок администратора
    elif data == 'admin_applications':
        await show_admin_applications(query, context)
    elif data == 'search_candidate':
        await search_candidate_start(query, context)
    elif data == 'blacklist_menu':
        await show_blacklist_menu(query)
    elif data == 'edit_template':
        await edit_template_start(query, context)
    elif data == 'toggle_recruitment':
        await toggle_recruitment(query, context)
    elif data == 'back_to_admin':
        await back_to_admin_menu(query)
    
    # Обработка callback'ов черного списка
    elif data == 'show_blocked':
        await show_blocked_list(query)
    elif data == 'block_user':
        await block_user_start(query, context)
    elif data == 'unblock_user':
        await unblock_user_start(query, context)
    elif data.startswith('approve_') or data.startswith('reject_'):
        await handle_approve_reject(query, context)

async def show_my_anketa(query, user_id):
    if not is_recruitment_open() and user_id not in ADMIN_IDS:
        await query.edit_message_text(
            "⚠️ Набор модераторов временно закрыт. Создание и редактирование анкет недоступно.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
        )
        return
    
    app = get_user_application(user_id)
    
    if app:
        text = f"📝 **Ваша анкета**\n\n"
        text += f"🆔 ID: `{app[0]}`\n"
        text += f"👤 Ник: @{app[2]}\n"
        text += f"🎂 Возраст: {app[3]}\n"
        text += f"📄 Описание:\n{app[4]}\n\n"
        text += f"📊 Статус: {app[5]}"
        
        keyboard = get_anketa_management_keyboard(True)
    else:
        text = "У вас пока нет анкеты. Хотите создать?"
        keyboard = get_anketa_management_keyboard(False)
    
    await query.edit_message_text(text, reply_markup=keyboard, parse_mode='Markdown')

async def show_my_applications(query, user_id):
    try:
        apps = get_user_applications(user_id)
        
        if apps:
            text = "📋 **Ваши заявки:**\n\n"
            for app in apps:
                status_emoji = "⏳" if app[5] == "pending" else "✅" if app[5] == "approved" else "❌"
                status_text = "На рассмотрении" if app[5] == "pending" else "Одобрена" if app[5] == "approved" else "Отклонена"
                text += f"{status_emoji} `{app[0]}` - {status_text}\n"
                text += f"📅 Создана: {app[7][:10]}\n\n"
        else:
            text = "У вас нет активных заявок."
        
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Ошибка в show_my_applications: {e}")
        await query.edit_message_text(
            "Произошла ошибка при загрузке заявок. Попробуйте ещё раз.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
        )

async def show_test_results(query, user_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM applications WHERE user_id = ? AND status IN ("approved", "rejected") ORDER BY updated_at DESC', (user_id,))
    app = cursor.fetchone()
    conn.close()
    
    if app:
        text = f"📊 **Итоги рассмотрения заявки**\n\n"
        text += f"🆔 Заявки: `{app[0]}`\n"
        text += f"📊 Статус: {'✅ Одобрено' if app[5] == 'approved' else '❌ Отклонено'}\n"
        if app[6]:
            text += f"💬 Комментарий администратора:\n{app[6]}"
    else:
        text = "У вас пока нет рассмотренных заявок."
    
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def start_create_anketa(query, user_id, context):
    if not is_recruitment_open():
        await query.edit_message_text(
            "⚠️ Набор модераторов временно закрыт.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
        )
        return
    
    template = get_anketa_template()
    await query.edit_message_text(
        f"📝 **Шаблон анкеты:**\n\n{template}\n\n"
        "Отправьте ваши ответы на эти вопросы одним сообщением.\n"
        "Просто напишите ответы по порядку, разделяя их переводом строки.\n\n"
        "Пример:\n"
        "Player123\n"
        "20\n"
        "Модерировал чаты в других играх\n"
        "Хочу помогать сообществу\n"
        "Ответственность, справедливость\n"
        "3-4 часа в день",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='my_anketa')]]),
        parse_mode='Markdown'
    )
    context.user_data['creating_anketa'] = True

async def start_edit_anketa(query, user_id, context):
    if not is_recruitment_open():
        await query.edit_message_text(
            "⚠️ Набор модераторов временно закрыт.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
        )
        return
    
    template = get_anketa_template()
    await query.edit_message_text(
        f"📝 **Текущий шаблон анкеты:**\n\n{template}\n\n"
        "Отправьте ваши новые ответы на эти вопросы одним сообщением.\n"
        "Просто напишите ответы по порядку, разделяя их переводом строки.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='my_anketa')]]),
        parse_mode='Markdown'
    )
    context.user_data['editing_anketa'] = True

async def delete_user_anketa(query, user_id):
    delete_application(user_id)
    await query.edit_message_text(
        "✅ Анкета успешно удалена!",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
    )

async def send_to_admins(query, user_id, context):
    if not is_recruitment_open():
        await query.edit_message_text(
            "⚠️ Набор модераторов временно закрыт.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
        )
        return
    
    app = get_user_application(user_id)
    if not app:
        await query.edit_message_text(
            "❌ У вас нет анкеты для отправки!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='my_anketa')]])
        )
        return
    
    # Отправляем анкету всем администраторам
    sent_count = 0
    for admin_id in ADMIN_IDS:
        try:
            text = f"📨 **Новая заявка на модератора**\n\n"
            text += f"🆔 Заявки: `{app[0]}`\n"
            text += f"👤 Пользователь: @{app[2]}\n"
            text += f"🆔 Telegram ID: `{app[1]}`\n"
            text += f"🎂 Возраст: {app[3]}\n"
            text += f"📄 О себе:\n{app[4]}\n\n"
            text += f"📅 Создана: {app[7]}"
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Одобрить", callback_data=f'approve_{app[0]}'),
                    InlineKeyboardButton("❌ Отклонить", callback_data=f'reject_{app[0]}')
                ]
            ]
            await context.bot.send_message(
                admin_id, 
                text, 
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode='Markdown'
            )
            sent_count += 1
        except Exception as e:
            logger.error(f"Ошибка отправки админу {admin_id}: {e}")
    
    if sent_count > 0:
        await query.edit_message_text(
            f"✅ Ваша анкета отправлена администраторам ({sent_count} из {len(ADMIN_IDS)})!\n"
            "Ожидайте решения. Статус заявки можно проверить в разделе 'Мои заявки'.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
        )
    else:
        await query.edit_message_text(
            "❌ Произошла ошибка при отправке. Попробуйте позже или обратитесь к администратору.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_main')]])
        )

async def back_to_main(query, user_id):
    if user_id in ADMIN_IDS:
        recruitment_status = "открыт ✅" if is_recruitment_open() else "закрыт ❌"
        await query.edit_message_text(
            f"👑 Панель администратора\n\nСтатус набора: {recruitment_status}",
            reply_markup=get_admin_keyboard()
        )
    else:
        if not is_recruitment_open():
            await query.edit_message_text(
                "Приветствую в программе по набору модеров в чат Aot:R\n\n"
                "⚠️ Набор модераторов временно закрыт.",
                reply_markup=get_main_keyboard()
            )
        else:
            await query.edit_message_text(
                "Приветствую в программе по набору модеров в чат Aot:R, "
                "вы должны будете заполнить вашу анкету.",
                reply_markup=get_main_keyboard()
            )

# Административные функции
async def show_admin_applications(query, context):
    try:
        apps = get_all_applications()
        
        if apps:
            text = "📋 **Активные заявки:**\n\n"
            for app in apps[:10]:
                text += f"🆔 `{app[0]}` - @{app[2]} - 📅 {app[7][:10]}\n"
            if len(apps) > 10:
                text += f"\n... и еще {len(apps) - 10} заявок"
        else:
            text = "Нет активных заявок."
        
        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
    except Exception as e:
        logger.error(f"Ошибка в show_admin_applications: {e}")
        await query.edit_message_text(
            "Произошла ошибка при загрузке заявок.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]])
        )

async def search_candidate_start(query, context):
    await query.edit_message_text(
        "🔍 Отправьте ID заявки (8 символов) или Telegram ID пользователя для поиска:",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]])
    )
    context.user_data['searching_candidate'] = True

async def show_blacklist_menu(query):
    keyboard = [
        [InlineKeyboardButton("📋 Список заблокированных", callback_data='show_blocked')],
        [InlineKeyboardButton("🚫 Заблокировать пользователя", callback_data='block_user')],
        [InlineKeyboardButton("✅ Разблокировать пользователя", callback_data='unblock_user')],
        [InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]
    ]
    await query.edit_message_text(
        "🚫 Управление чёрным списком",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def show_blocked_list(query):
    blocked = get_blacklist()
    if blocked:
        text = "🚫 **Заблокированные пользователи:**\n\n"
        for user in blocked:
            text += f"🆔 {user[0]} - @{user[1]} - {user[2]}\n"
    else:
        text = "Список заблокированных пуст."
    keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='blacklist_menu')]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

async def block_user_start(query, context):
    await query.edit_message_text(
        "Отправьте Telegram ID пользователя для блокировки:",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
    )
    context.user_data['blocking_user'] = True

async def unblock_user_start(query, context):
    await query.edit_message_text(
        "Отправьте Telegram ID пользователя для разблокировки\n"
        "Или используйте команду в чате: разбан {ID}",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
    )
    context.user_data['unblocking_user'] = True

async def edit_template_start(query, context):
    template = get_anketa_template()
    await query.edit_message_text(
        f"✏️ **Текущий шаблон анкеты:**\n\n{template}\n\n"
        "Отправьте новый текст для шаблона анкеты.\n"
        "Этот шаблон будет виден кандидатам при создании анкеты.",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='back_to_admin')]]),
        parse_mode='Markdown'
    )
    context.user_data['editing_template'] = True

async def toggle_recruitment(query, context):
    current_status = is_recruitment_open()
    new_status = not current_status
    
    set_recruitment_status(new_status)
    
    # Отправляем уведомление всем пользователям
    if new_status:
        message = "🟢 Набор модераторов открыт! Вы можете подать заявку через бота."
    else:
        message = "🔴 Набор модераторов закрыт. Новые заявки временно не принимаются."
    
    sent_count = await notify_all_users(context, message)
    
    status_text = "открыт ✅" if new_status else "закрыт ❌"
    await query.edit_message_text(
        f"✅ Статус набора изменен!\n\n"
        f"Текущий статус: {status_text}\n"
        f"Уведомление отправлено {sent_count} пользователям.",
        reply_markup=get_admin_keyboard()
    )

async def back_to_admin_menu(query):
    recruitment_status = "открыт ✅" if is_recruitment_open() else "закрыт ❌"
    await query.edit_message_text(
        f"👑 Панель администратора\n\nСтатус набора: {recruitment_status}",
        reply_markup=get_admin_keyboard()
    )

async def handle_approve_reject(query, context):
    data = query.data
    user_id = query.from_user.id
    
    if user_id not in ADMIN_IDS:
        return
    
    if data.startswith('approve_'):
        app_id = data.replace('approve_', '')
        update_application_status(app_id, 'approved', 'Поздравляем! Ваша заявка одобрена!')
        app = get_application_by_id(app_id)
        if app:
            try:
                await context.bot.send_message(
                    app[1],
                    "🎉 Поздравляем! Ваша заявка на модератора одобрена!\n"
                    "С вами свяжется администратор для дальнейших инструкций."
                )
            except:
                pass
        await query.edit_message_text(
            f"✅ Заявка {app_id} одобрена! Пользователь уведомлен.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]])
        )
    
    elif data.startswith('reject_'):
        app_id = data.replace('reject_', '')
        context.user_data['rejecting_app'] = app_id
        await query.edit_message_text(
            f"Введите причину отклонения заявки {app_id}\n"
            "Или отправьте 'нет' для отклонения без комментария:",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='back_to_admin')]])
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    
    if is_blacklisted(user_id) and user_id not in ADMIN_IDS:
        await update.message.reply_text("⛔ Вы заблокированы и не можете использовать бота.")
        return
    
    # Обработка отклонения заявки (для админов)
    if user_id in ADMIN_IDS and context.user_data.get('rejecting_app'):
        app_id = context.user_data['rejecting_app']
        comment = text if text.lower() != 'нет' else "Без комментария"
        
        update_application_status(app_id, 'rejected', comment)
        app = get_application_by_id(app_id)
        if app:
            try:
                await context.bot.send_message(
                    app[1],
                    f"❌ Ваша заявка на модератора отклонена.\n"
                    f"Причина: {comment}"
                )
            except:
                pass
        
        context.user_data.pop('rejecting_app', None)
        await update.message.reply_text(
            f"❌ Заявка {app_id} отклонена. Пользователь уведомлен.",
            reply_markup=get_admin_keyboard()
        )
        return
    
    # Проверка статуса набора для пользователей
    if user_id not in ADMIN_IDS and not is_recruitment_open():
        if context.user_data.get('creating_anketa') or context.user_data.get('editing_anketa'):
            context.user_data.pop('creating_anketa', None)
            context.user_data.pop('editing_anketa', None)
            await update.message.reply_text(
                "⚠️ Набор модераторов был закрыт. Ваши изменения не сохранены.",
                reply_markup=get_main_keyboard()
            )
            return
    
    # Обработка создания/редактирования анкеты
    if context.user_data.get('creating_anketa') or context.user_data.get('editing_anketa'):
        try:
            # Разбиваем текст на строки и берем непустые
            answers = [line.strip() for line in text.split('\n') if line.strip()]
            
            if len(answers) < 2:
                await update.message.reply_text(
                    "❌ Слишком мало информации. Пожалуйста, ответьте на все вопросы из шаблона.\n"
                    "Отправьте /start чтобы начать заново."
                )
                return
            
            # Первая строка - возраст, остальное - описание
            age = answers[0] if len(answers) > 0 else "Не указан"
            description = '\n'.join(answers[1:]) if len(answers) > 1 else answers[0]
            
            username = update.effective_user.username or f"user{user_id}"
            
            if context.user_data.get('creating_anketa'):
                app_id = create_application(user_id, username, age, description)
                context.user_data.pop('creating_anketa', None)
                
                # Показываем созданную анкету и предлагаем отправить
                keyboard = [
                    [InlineKeyboardButton("📤 Отправить администраторам", callback_data='send_to_admins')],
                    [InlineKeyboardButton("✏️ Редактировать", callback_data='edit_anketa')],
                    [InlineKeyboardButton("🔙 В главное меню", callback_data='back_to_main')]
                ]
                
                await update.message.reply_text(
                    f"✅ Анкета успешно создана!\n\n"
                    f"🆔 ID: `{app_id}`\n"
                    f"🎂 Возраст: {age}\n"
                    f"📄 Описание:\n{description}\n\n"
                    f"Что хотите сделать дальше?",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                    parse_mode='Markdown'
                )
            else:
                update_application(user_id, age, description)
                context.user_data.pop('editing_anketa', None)
                
                keyboard = [
                    [InlineKeyboardButton("📤 Отправить администраторам", callback_data='send_to_admins')],
                    [InlineKeyboardButton("✏️ Редактировать ещё раз", callback_data='edit_anketa')],
                    [InlineKeyboardButton("🔙 В главное меню", callback_data='back_to_main')]
                ]
                
                await update.message.reply_text(
                    f"✅ Анкета успешно обновлена!\n\n"
                    f"🎂 Возраст: {age}\n"
                    f"📄 Описание:\n{description}\n\n"
                    f"Что хотите сделать дальше?",
                    reply_markup=InlineKeyboardMarkup(keyboard),
                    parse_mode='Markdown'
                )
        except Exception as e:
            logger.error(f"Ошибка создания анкеты: {e}")
            await update.message.reply_text(
                f"❌ Произошла ошибка: {e}\n"
                "Попробуйте ещё раз или обратитесь к администратору."
            )
        return
    
    # Обработка административных команд
    if user_id in ADMIN_IDS:
        # Поиск кандидата
        if context.user_data.get('searching_candidate'):
            context.user_data.pop('searching_candidate', None)
            app = get_application_by_id(text) if len(text) == 8 else None
            
            if not app:
                # Попробуем найти по Telegram ID
                conn = sqlite3.connect(DB_NAME)
                cursor = conn.cursor()
                try:
                    target_id = int(text)
                    cursor.execute('SELECT * FROM applications WHERE user_id = ?', (target_id,))
                    app = cursor.fetchone()
                except:
                    pass
                conn.close()
            
            if app:
                result_text = f"🔍 **Найдена заявка:**\n\n"
                result_text += f"🆔: `{app[0]}`\n"
                result_text += f"👤 Пользователь: @{app[2]}\n"
                result_text += f"🆔 Telegram: `{app[1]}`\n"
                result_text += f"🎂 Возраст: {app[3]}\n"
                result_text += f"📄 Описание: {app[4]}\n"
                result_text += f"📊 Статус: {app[5]}"
                
                keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data='back_to_admin')]]
                await update.message.reply_text(
                    result_text, 
                    reply_markup=InlineKeyboardMarkup(keyboard),
                    parse_mode='Markdown'
                )
            else:
                await update.message.reply_text(
                    "❌ Заявка не найдена.",
                    reply_markup=get_admin_keyboard()
                )
            return
        
        # Редактирование шаблона
        if context.user_data.get('editing_template'):
            update_anketa_template(text)
            context.user_data.pop('editing_template', None)
            await update.message.reply_text(
                "✅ Шаблон анкеты обновлён!\n"
                "Теперь кандидаты будут видеть новый шаблон при создании анкеты.",
                reply_markup=get_admin_keyboard()
            )
            return
        
        # Блокировка пользователя
        if context.user_data.get('blocking_user'):
            try:
                target_id = int(text)
                add_to_blacklist(target_id, f"user{target_id}", user_id)
                context.user_data.pop('blocking_user', None)
                
                try:
                    await context.bot.send_message(
                        target_id,
                        "⛔ Вы были заблокированы и больше не можете отправлять заявки."
                    )
                except:
                    pass
                
                await update.message.reply_text(
                    f"✅ Пользователь {target_id} заблокирован.",
                    reply_markup=get_admin_keyboard()
                )
            except ValueError:
                await update.message.reply_text(
                    "❌ Неверный ID пользователя. Введите число.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
                )
            return
        
        # Разблокировка пользователя
        if context.user_data.get('unblocking_user'):
            try:
                target_id = int(text)
                remove_from_blacklist(target_id)
                context.user_data.pop('unblocking_user', None)
                
                try:
                    await context.bot.send_message(
                        target_id,
                        "✅ Вы были разблокированы и снова можете отправлять заявки."
                    )
                except:
                    pass
                
                await update.message.reply_text(
                    f"✅ Пользователь {target_id} разблокирован.",
                    reply_markup=get_admin_keyboard()
                )
            except ValueError:
                await update.message.reply_text(
                    "❌ Неверный ID пользователя. Введите число.",
                    reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 Отмена", callback_data='blacklist_menu')]])
                )
            return
        
        # Команда разбан
        if text.lower().startswith('разбан'):
            try:
                parts = text.split()
                if len(parts) == 2:
                    target_id = int(parts[1])
                    remove_from_blacklist(target_id)
                    
                    try:
                        await context.bot.send_message(
                            target_id,
                            "✅ Вы были разблокированы и снова можете отправлять заявки."
                        )
                    except:
                        pass
                    
                    await update.message.reply_text(
                        f"✅ Пользователь {target_id} разблокирован.",
                        reply_markup=get_admin_keyboard()
                    )
                else:
                    raise ValueError
            except:
                await update.message.reply_text(
                    "❌ Неверный формат. Используйте: разбан {ID}"
                )
            return

def main():
    # Инициализация базы данных
    init_db()
    
    # Создание приложения
    application = Application.builder().token(TOKEN).build()
    
    # Регистрация обработчиков
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Запуск бота
    print("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()