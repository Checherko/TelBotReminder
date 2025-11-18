from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, CommandHandler, CallbackQueryHandler
from datetime import datetime, timedelta
import pytz
import logging

from config import TIMEZONE
from utils.database import get_db, add_reminder, get_user_reminders, delete_reminder

# Set up logging
logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)
logger = logging.getLogger(__name__)

# Time parsing helpers
def parse_time_input(time_str: str) -> datetime:
    """Parse time input from user (e.g., 'in 1h30m', 'tomorrow 10:00')"""
    time_str = time_str.lower().strip()
    now = datetime.now(pytz.timezone(TIMEZONE))
    
    if time_str.startswith('in '):
        # Relative time (e.g., 'in 1h30m')
        time_str = time_str[3:].strip()
        delta = timedelta()
        
        # Parse hours and minutes
        if 'h' in time_str:
            h_part = time_str.split('h')[0]
            if h_part.isdigit():
                delta += timedelta(hours=int(h_part))
                time_str = time_str.split('h', 1)[1]
        
        if 'm' in time_str:
            m_part = time_str.split('m')[0]
            if m_part.isdigit():
                delta += timedelta(minutes=int(m_part))
        
        return now + delta
    
    # TODO: Add more time parsing options (e.g., 'tomorrow 10:00', 'friday 18:30')
    
    # If we can't parse the time, default to 1 hour from now
    return now + timedelta(hours=1)

# Command handlers
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a welcome message when the command /start is issued."""
    user = update.effective_user
    welcome_text = (
        f"Привет, {user.first_name}! 👋\n\n"
        "Я бот для напоминаний. Вот что я умею:\n"
        "/new - Создать новое напоминание\n"
        "/list - Показать все активные напоминания\n"
        "/help - Показать справку по командам"
    )
    await update.message.reply_text(welcome_text)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /help is issued."""
    help_text = (
        "📋 *Доступные команды:*\n\n"
        "/new - Создать новое напоминание\n"
        "Пример: `/new Купить молоко в 18:00`\n\n"
        "/list - Показать все активные напоминания\n"
        "/delete [ID] - Удалить напоминание по ID\n"
        "\nКак указать время?\n"
        "- `in 1h30m` - через 1 час 30 минут\n"
        "- `завтра 10:00` - завтра в 10:00\n"
        "- `пятница 18:30` - в следующую пятницу в 18:30"
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def new_reminder(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Create a new reminder."""
    if not context.args:
        await update.message.reply_text(
            "Пожалуйста, укажите текст напоминания и время.\n"
            "Например: `/new Позвонить маме завтра в 19:00`",
            parse_mode='Markdown'
        )
        return
    
    # Join the message parts and parse time
    message_text = ' '.join(context.args)
    
    # Simple time parsing (can be improved)
    time_keywords = ['в ', 'в ', 'в ']  # Common time indicators in Russian
    time_part = None
    text_part = message_text
    
    for keyword in time_keywords:
        if keyword in message_text.lower():
            time_part = message_text[message_text.lower().find(keyword) + len(keyword):].strip()
            text_part = message_text[:message_text.lower().find(keyword)].strip()
            break
    
    if not time_part:
        # Default to 1 hour from now if no time specified
        reminder_time = datetime.now(pytz.timezone(TIMEZONE)) + timedelta(hours=1)
        text_part = message_text
    else:
        try:
            reminder_time = parse_time_input(time_part)
        except Exception as e:
            logger.error(f"Error parsing time: {e}")
            await update.message.reply_text(
                "Не удалось распознать время. Пожалуйста, укажите время в формате:\n"
                "- `в 18:30` - сегодня в 18:30\n"
                "- `завтра в 10:00` - завтра в 10:00\n"
                "- `через 2ч` - через 2 часа",
                parse_mode='Markdown'
            )
            return
    
    # Add reminder to database
    db = next(get_db())
    reminder = add_reminder(
        db=db,
        user_id=update.effective_user.id,
        chat_id=update.effective_chat.id,
        text=text_part,
        reminder_time=reminder_time
    )
    
    # Format time for display
    formatted_time = reminder_time.strftime('%d.%m.%Y в %H:%M')
    
    # Create inline keyboard for quick actions
    keyboard = [
        [
            InlineKeyboardButton("❌ Удалить", callback_data=f"delete_{reminder.id}"),
            InlineKeyboardButton("🔄 Повторять ежедневно", callback_data=f"repeat_daily_{reminder.id}")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        f"✅ Напоминание создано!\n"
        f"📝 *{text_part}*\n"
        f"⏰ {formatted_time}",
        parse_mode='Markdown',
        reply_markup=reply_markup
    )
    
    # Schedule the reminder
    context.job_queue.run_once(
        send_reminder,
        when=reminder_time,
        data={
            'chat_id': update.effective_chat.id,
            'reminder_id': reminder.id,
            'text': text_part
        },
        name=f"reminder_{reminder.id}"
    )

async def list_reminders(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """List all active reminders for the user."""
    db = next(get_db())
    reminders = get_user_reminders(db, update.effective_user.id)
    
    if not reminders:
        await update.message.reply_text("У вас пока нет активных напоминаний.\n"
                                     "Создайте новое с помощью команды /new")
        return
    
    response = "📋 *Ваши напоминания:*\n\n"
    
    for reminder in reminders:
        time_str = reminder.reminder_time.strftime('%d.%m.%Y в %H:%M')
        response += f"🔹 *{reminder.id}* - {reminder.text}\n"
        response += f"   ⏰ {time_str}"
        if reminder.is_recurring and reminder.recurring_interval:
            response += " 🔄"
        response += "\n\n"
    
    response += "\nДля удаления используйте /delete [ID]"
    
    await update.message.reply_text(response, parse_mode='Markdown')

async def delete_reminder_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Delete a reminder by ID."""
    if not context.args or not context.args[0].isdigit():
        await update.message.reply_text(
            "Пожалуйста, укажите ID напоминания для удаления.\n"
            "Пример: `/delete 123`\n\n"
            "Чтобы посмотреть список ваших напоминаний, используйте /list",
            parse_mode='Markdown'
        )
        return
    
    reminder_id = int(context.args[0])
    db = next(get_db())
    
    if delete_reminder(db, reminder_id, update.effective_user.id):
        # Remove the job if it exists
        job_name = f"reminder_{reminder_id}"
        for job in context.job_queue.get_jobs_by_name(job_name):
            job.schedule_removal()
        
        await update.message.reply_text(f"✅ Напоминание #{reminder_id} удалено.")
    else:
        await update.message.reply_text(
            "❌ Не удалось найти напоминание с таким ID.\n"
            "Проверьте правильность ID с помощью команды /list"
        )

# Callback query handlers
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle button callbacks."""
    query = update.callback_query
    await query.answer()
    
    if query.data.startswith('delete_'):
        # Handle delete button
        reminder_id = int(query.data.split('_')[1])
        db = next(get_db())
        
        if delete_reminder(db, reminder_id, query.from_user.id):
            # Remove the job if it exists
            job_name = f"reminder_{reminder_id}"
            for job in context.job_queue.get_jobs_by_name(job_name):
                job.schedule_removal()
            
            await query.edit_message_text("✅ Напоминание удалено.")
        else:
            await query.answer("❌ Не удалось удалить напоминание.")
    
    elif query.data.startswith('repeat_daily_'):
        # Handle repeat daily button
        reminder_id = int(query.data.split('_')[2])
        db = next(get_db())
        
        # Update the reminder to be recurring
        reminder = db.query(Reminder).filter(
            Reminder.id == reminder_id,
            Reminder.user_id == query.from_user.id
        ).first()
        
        if reminder:
            reminder.is_recurring = True
            reminder.recurring_interval = '1d'  # Daily
            db.commit()
            
            # Update the job to be recurring
            job_name = f"reminder_{reminder_id}"
            for job in context.job_queue.get_jobs_by_name(job_name):
                job.schedule_removal()
            
            # Schedule the recurring reminder
            context.job_queue.run_repeating(
                send_reminder,
                interval=timedelta(days=1),
                first=reminder.reminder_time,
                data={
                    'chat_id': reminder.chat_id,
                    'reminder_id': reminder.id,
                    'text': reminder.text
                },
                name=job_name
            )
            
            await query.edit_message_text(
                f"✅ Напоминание обновлено!\n"
                f"📝 *{reminder.text}*\n"
                f"⏰ {reminder.reminder_time.strftime('%H:%M')} (ежедневно)",
                parse_mode='Markdown'
            )
        else:
            await query.answer("❌ Не удалось обновить напоминание.")

# Job function to send reminders
async def send_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send the reminder message."""
    job = context.job
    chat_id = job.data['chat_id']
    reminder_id = job.data['reminder_id']
    text = job.data['text']
    
    # Check if we should update the next occurrence for recurring reminders
    db = next(get_db())
    reminder = db.query(Reminder).filter(Reminder.id == reminder_id).first()
    
    if not reminder or not reminder.is_active:
        # Reminder was deleted or deactivated
        return
    
    # Send the reminder
    await context.bot.send_message(
        chat_id=chat_id,
        text=f"🔔 *Напоминание!*\n\n{text}",
        parse_mode='Markdown'
    )
    
    # Update next occurrence for recurring reminders
    if reminder.is_recurring and reminder.recurring_interval:
        # Calculate next reminder time
        if reminder.recurring_interval == '1d':
            next_time = reminder.reminder_time + timedelta(days=1)
        # Add more intervals as needed
        
        # Update the reminder time in the database
        reminder.reminder_time = next_time
        db.commit()
    else:
        # For one-time reminders, mark as inactive
        reminder.is_active = False
        db.commit()

# Register command handlers
def setup_handlers(application):
    """Register all command and callback handlers."""
    # Command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("new", new_reminder))
    application.add_handler(CommandHandler("list", list_reminders))
    application.add_handler(CommandHandler("delete", delete_reminder_command))
    
    # Callback query handler
    application.add_handler(CallbackQueryHandler(button_callback))
