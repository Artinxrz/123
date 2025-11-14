# bot_logic.py
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    CallbackQueryHandler,
    ConversationHandler
)
import re
from datetime import datetime
from functools import wraps

import config
from database import add_or_get_user, set_user_email, get_user_status, get_all_users
from payment import create_payment_link

# Conversation states
EMAIL_INPUT = range(1)

# Email validation regex
EMAIL_REGEX = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'

# --- Admin Decorator ---
def admin_only(func):
    @wraps(func)
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
        user_id = update.effective_user.id
        if user_id != config.ADMIN_TELEGRAM_ID:
            print(f"Unauthorized access denied for {user_id}.")
            return
        return await func(update, context, *args, **kwargs)
    return wrapped

# --- User-facing Commands ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Sends a welcome message and the main menu."""
    user = update.effective_user
    add_or_get_user(user.id)

    welcome_text = f"سلام {user.mention_html()}! به ربات فروش اشتراک ChatGPT خوش آمدید."

    keyboard = [
        [InlineKeyboardButton("خرید اشتراک (۳۰ روزه - ۱۵۰ هزار تومان)", callback_data='buy_subscription')],
        [InlineKeyboardButton("وضعیت اشتراک من", callback_data='my_account')],
        [InlineKeyboardButton("پشتیبانی", callback_data='support'), InlineKeyboardButton("راهنما", callback_data='help')],
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_html(welcome_text, reply_markup=reply_markup)
    elif update.callback_query:
        await update.callback_query.edit_message_text(welcome_text, reply_markup=reply_markup, parse_mode='HTML')

    return ConversationHandler.END

async def buy_subscription_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Asks the user for their email."""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(text="لطفا ایمیل خود را برای ارسال دعوت‌نامه ChatGPT Workspace وارد کنید:")
    return EMAIL_INPUT

async def email_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Handles email input and generates a payment link."""
    user_id = update.effective_user.id
    email = update.message.text

    if not re.match(EMAIL_REGEX, email):
        await update.message.reply_text("ایمیل وارد شده نامعتبر است. لطفا یک ایمیل صحیح وارد کنید.")
        return EMAIL_INPUT

    set_user_email(user_id, email)
    amount = 150000
    payment_link = create_payment_link(amount, user_id, email)

    if payment_link:
        keyboard = [[InlineKeyboardButton("پرداخت", url=payment_link)]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(
            "ایمیل شما ثبت شد. برای تکمیل خرید، از طریق دکمه زیر پرداخت را انجام دهید.",
            reply_markup=reply_markup
        )
    else:
        await update.message.reply_text("خطا در ایجاد لینک پرداخت. لطفا با پشتیبانی تماس بگیرید.")

    return ConversationHandler.END

async def my_account(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the user's subscription status."""
    query = update.callback_query
    await query.answer()

    user_data = get_user_status(update.effective_user.id)

    if user_data and user_data['subscription_status'] == 'active':
        expiration_date = datetime.fromisoformat(user_data['expiration_date']).strftime('%Y-%m-%d %H:%M')
        message = (
            f"وضعیت اشتراک شما: **فعال** ✅\n"
            f"ایمیل: `{user_data['email']}`\n"
            f"تاریخ انقضا: {expiration_date}"
        )
    else:
        message = "شما در حال حاضر هیچ اشتراک فعالی ندارید."

    keyboard = [[InlineKeyboardButton("بازگشت به منوی اصلی", callback_data='back_to_main')]]
    await query.edit_message_text(text=message, parse_mode='Markdown', reply_markup=InlineKeyboardMarkup(keyboard))

async def support(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("بازگشت به منوی اصلی", callback_data='back_to_main')]]
    await query.edit_message_text(text="برای پشتیبانی با ادمین در ارتباط باشید: @AdminUsername", reply_markup=InlineKeyboardMarkup(keyboard))

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("بازگشت به منوی اصلی", callback_data='back_to_main')]]
    await query.edit_message_text(text="این ربات برای فروش خودکار اشتراک ChatGPT Workspace طراحی شده است.", reply_markup=InlineKeyboardMarkup(keyboard))

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Cancels the current conversation."""
    await update.message.reply_text("عملیات لغو شد. برای شروع مجدد /start را بزنید.")
    return ConversationHandler.END

# --- Admin Commands ---

@admin_only
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Displays the admin panel."""
    admin_text = "پنل مدیریت ربات:\n/allusers - مشاهده همه کاربران\n/userstatus <ID> - بررسی وضعیت کاربر"
    await update.message.reply_text(admin_text)

@admin_only
async def list_all_users(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Lists all users in the database."""
    users = get_all_users()
    if not users:
        await update.message.reply_text("هیچ کاربری در پایگاه داده یافت نشد.")
        return

    message = "لیست کاربران:\n\n"
    for user in users:
        status = user['subscription_status']
        exp_date = user['expiration_date']
        exp_str = datetime.fromisoformat(exp_date).strftime('%Y-%m-%d') if exp_date else "N/A"
        message += f"ID: `{user['telegram_id']}`\nEmail: `{user['email']}`\nStatus: `{status}` | Expires: `{exp_str}`\n---\n"

        if len(message) > 3500: # Avoid hitting Telegram message length limit
            await update.message.reply_text(message, parse_mode='Markdown')
            message = ""

    if message:
        await update.message.reply_text(message, parse_mode='Markdown')

@admin_only
async def get_user_info(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Gets detailed status for a specific user."""
    try:
        user_id_to_check = int(context.args[0])
        user_data = get_user_status(user_id_to_check)
        if not user_data:
            await update.message.reply_text("کاربری با این شناسه یافت نشد.")
            return

        exp_date = user_data['expiration_date']
        exp_str = datetime.fromisoformat(exp_date).strftime('%Y-%m-%d %H:%M') if exp_date else "N/A"
        join_date = datetime.fromisoformat(user_data['join_date']).strftime('%Y-%m-%d %H:%M')

        message = (
            f"اطلاعات کاربر: `{user_id_to_check}`\n"
            f"ایمیل: `{user_data['email']}`\n"
            f"وضعیت اشتراک: `{user_data['subscription_status']}`\n"
            f"تاریخ انقضا: `{exp_str}`\n"
            f"تاریخ عضویت: `{join_date}`"
        )
        await update.message.reply_text(message, parse_mode='Markdown')

    except (IndexError, ValueError):
        await update.message.reply_text("لطفا دستور را به این صورت استفاده کنید: /userstatus <telegram_id>")

# --- Error Handler ---
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Log the error and send a telegram message to notify the developer."""
    print(f"Exception while handling an update: {context.error}")
    # Here you could add more detailed logging or send a notification to yourself

def setup_handlers(application: Application) -> None:
    """Adds all handlers to the application."""

    conv_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(buy_subscription_start, pattern='^buy_subscription$')],
        states={
            EMAIL_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, email_handler)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
        map_to_parent={ ConversationHandler.END: ConversationHandler.END }
    )

    main_menu_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            ConversationHandler.END: [
                conv_handler,
                CallbackQueryHandler(my_account, pattern='^my_account$'),
                CallbackQueryHandler(support, pattern='^support$'),
                CallbackQueryHandler(help_command, pattern='^help$'),
                CallbackQueryHandler(start, pattern='^back_to_main$'),
            ]
        },
        fallbacks=[CommandHandler("start", start)],
    )

    application.add_handler(main_menu_handler)

    # Admin handlers
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CommandHandler("allusers", list_all_users))
    application.add_handler(CommandHandler("userstatus", get_user_info))

    # Error handler
    application.add_error_handler(error_handler)
